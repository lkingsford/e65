#!/usr/bin/env python3
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from e65.instructions import (
    ArithmeticOperation,
    BitOperation,
    ConditionalJump,
    Consume,
    Instruction,
    JumpDestination,
    LogicOperation,
    MemoryOperation,
    SaveAddress,
    Source,
    StackOperation,
    instruction_high,
)

WORD_MASK = 0xFFF
WORD_MIN = -(1 << 11)      # -2048
WORD_MAX = (1 << 12) - 1   # 4095
NOP = instruction_high[Instruction.NOP]


class AsmError(Exception):
    def __init__(self, message: str, file: str | None = None, line: int | None = None):
        self.message = message
        self.file = file
        self.line = line
        super().__init__(str(self))

    def __str__(self) -> str:
        if self.file is not None and self.line is not None:
            return f"{self.file}:{self.line}: {self.message}"
        return self.message


@dataclass
class Line:
    file: str
    line: int
    text: str


@dataclass(frozen=True)
class OpSpec:
    mnemonic: str
    opcode: int
    takes_immediate: bool


def build_op_table() -> dict[str, dict[bool, OpSpec]]:
    # mnemonic(lower) -> {takes_immediate: OpSpec}
    table: dict[str, dict[bool, OpSpec]] = {}

    def add(mnemonic: str, opcode: int, takes_immediate: bool) -> None:
        key = mnemonic.lower()
        table.setdefault(key, {})[takes_immediate] = OpSpec(key, opcode & WORD_MASK, takes_immediate)

    def add_src_cons(mnemonic: str, base: int) -> None:
        for src in Source:
            for cons in Consume:
                name = mnemonic + ("" if cons == Consume.true else "?")
                add(name, base + src.value + cons.value, src == Source.immediate)

    def add_cons_only(mnemonic: str, base: int) -> None:
        for cons in Consume:
            name = mnemonic + ("" if cons == Consume.true else "?")
            add(name, base + cons.value, False)

    def add_src_only(mnemonic: str, base: int) -> None:
        for src in Source:
            add(mnemonic, base + src.value, src == Source.immediate)

    # NOP / SWP
    add("nop", instruction_high[Instruction.NOP], False)
    add("swp", instruction_high[Instruction.SWP], False)

    # SIGN (Source, Consume)
    add_src_cons("sign", instruction_high[Instruction.SIGN])

    # PUSH: base + push + Source + Consume
    add_src_cons("push", instruction_high[Instruction.PUSH] + StackOperation.push.value)
    # POP: base + pop + Consume (no immediate)
    add_cons_only("pop", instruction_high[Instruction.POP] + StackOperation.pop.value)

    # PEEK: base + peek + Consume (no immediate in encoding)
    add_cons_only("peek", instruction_high[Instruction.PEEK] + MemoryOperation.peek.value)
    # POKE: base + poke + Source + Consume
    add_src_cons("poke", instruction_high[Instruction.POKE] + MemoryOperation.poke.value)

    # JMP / JMPR / CALL / CALLR
    for save, sname in ((SaveAddress.false, "jmp"), (SaveAddress.true, "call")):
        for dest, dname in ((JumpDestination.absolute, ""), (JumpDestination.relative, "r")):
            # JMPR / CALLR naming; also keep JMP/CALL with relative bit via explicit JMPR/CALLR mnemonics
            mnemonic = sname + dname
            # but we want JMP, JMPR, CALL, CALLR specifically
            if save == SaveAddress.false and dest == JumpDestination.absolute:
                mnemonic = "jmp"
            elif save == SaveAddress.false and dest == JumpDestination.relative:
                mnemonic = "jmpr"
            elif save == SaveAddress.true and dest == JumpDestination.absolute:
                mnemonic = "call"
            elif save == SaveAddress.true and dest == JumpDestination.relative:
                mnemonic = "callr"
            base = instruction_high[Instruction.JMP] + dest.value + save.value
            add_src_only(mnemonic, base)

    # CMP (Source only)
    add_src_only("cmp", instruction_high[Instruction.CMP])

    # Conditional jumps (Consume only) share CMP high
    for cond in ConditionalJump:
        add_cons_only(cond.name.lower(), instruction_high[Instruction.CMP] + cond.value)

    # Arithmetic
    for op, name in [
        (ArithmeticOperation.add, "add"),
        (ArithmeticOperation.sub, "sub"),
        (ArithmeticOperation.mul, "mul"),
        (ArithmeticOperation.div, "div"),
    ]:
        add_src_cons(name, instruction_high[Instruction[name.upper()]] + op.value)

    # Logic
    add("not", instruction_high[Instruction.NOT] + LogicOperation._not.value, False)
    for op, name in [
        (LogicOperation._and, "and"),
        (LogicOperation._or, "or"),
        (LogicOperation._xor, "xor"),
    ]:
        add_src_cons(name, instruction_high[Instruction[name.upper()]] + op.value)

    # Bit shifts (Consume only)
    for op, name in [(BitOperation.shl, "shl"), (BitOperation.shr, "shr")]:
        add_cons_only(name, instruction_high[Instruction[name.upper()]] + op.value)

    return table


OP_TABLE = build_op_table()


def is_ident_start(ch: str) -> bool:
    return ch.isalpha() or ch == "_"


def is_ident_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def strip_comment(line: str) -> str:
    # Comments defined as everything including/following ';'
    if ";" in line:
        return line.split(";", 1)[0]
    return line


def parse_int_token(tok: str, file: str, line: int) -> int:
    t = tok.strip()
    if not t:
        raise AsmError("unexpected number", file, line)
    sign = 1
    if t[0] == "+":
        t = t[1:]
    elif t[0] == "-":
        sign = -1
        t = t[1:]
    if not t:
        raise AsmError("unexpected number", file, line)
    try:
        if t.lower().startswith("0x"):
            val = int(t, 16)
        elif t.lower().startswith("0b"):
            val = int(t, 2)
        elif t.isdigit():
            val = int(t, 10)
        else:
            raise ValueError
    except ValueError:
        raise AsmError(f"invalid number '{tok}'", file, line)
    return sign * val


def check_word_range(value: int, file: str, line: int, what: str = "number out of range") -> int:
    if value < WORD_MIN or value > WORD_MAX:
        raise AsmError(f"{what}: {value}", file, line)
    return value & WORD_MASK


def parse_number_or_expr(tok: str, labels: dict[str, int] | None, file: str, line: int, allow_labels: bool) -> int:
    # label (+|-|*) number ... left-to-right, whitespace optional
    s = "".join(tok.split())
    if not s:
        raise AsmError("unexpected number", file, line)
    i = 0
    # base token: number or ident
    if is_ident_start(s[i]):
        j = i + 1
        while j < len(s) and is_ident_char(s[j]):
            j += 1
        name = s[i:j]
        i = j
        if not allow_labels or labels is None:
            raise AsmError(f"undefined label '{name}'", file, line)
        if name not in labels:
            raise AsmError(f"undefined label '{name}'", file, line)
        value = labels[name]
    else:
        # number (possibly signed)
        j = i
        if j < len(s) and s[j] in "+-":
            j += 1
        if j >= len(s):
            raise AsmError(f"invalid number '{tok}'", file, line)
        if s[j:j+2].lower() in ("0x", "0b"):
            j += 2
            while j < len(s) and s[j].isalnum():
                j += 1
        else:
            if not s[j].isdigit():
                raise AsmError(f"invalid number '{tok}'", file, line)
            while j < len(s) and s[j].isdigit():
                j += 1
        base_tok = s[i:j]
        i = j
        value = parse_int_token(base_tok, file, line)

    # parse suffix ops
    while i < len(s):
        op = s[i]
        if op not in "+-*":
            raise AsmError(f"invalid number '{tok}'", file, line)
        i += 1
        j = i
        if j < len(s) and s[j] in "+-":
            j += 1
        if j >= len(s):
            raise AsmError(f"invalid number '{tok}'", file, line)
        if s[j:j+2].lower() in ("0x", "0b"):
            j += 2
            while j < len(s) and s[j].isalnum():
                j += 1
        else:
            if not s[j].isdigit():
                raise AsmError(f"invalid number '{tok}'", file, line)
            while j < len(s) and s[j].isdigit():
                j += 1
        num_tok = s[i:j]
        rhs = parse_int_token(num_tok, file, line)
        if op == "+":
            value = value + rhs
        elif op == "-":
            value = value - rhs
        else:
            value = value * rhs
        if value < WORD_MIN or value > WORD_MAX:
            raise AsmError(f"label arithmetic out of range: {value}", file, line)
        i = j

    return value


def tokenize_data(text: str) -> list[str]:
    # split by whitespace, but also split tokens that contain label+op without spaces is already fine
    return [t for t in text.strip().split() if t]


def split_code_line(text: str) -> tuple[str | None, str | None]:
    # returns (label, rest) where rest is instruction text or None
    s = text.strip()
    if not s:
        return None, None
    # label?
    # A label token is ident followed by ':' 
    m = None
    # find first ':' 
    if ":" in s:
        left, right = s.split(":", 1)
        left = left.strip()
        if left and is_ident_start(left[0]) and all(is_ident_char(c) for c in left[1:]):
            label = left
            rest = right.strip() or None
            return label, rest
    return None, s


def read_source(path: Path, seen: set[Path] | None = None) -> list[Line]:
    if seen is None:
        seen = set()
    real = path.resolve()
    if real in seen:
        # need file:line of include; handled by caller
        raise AsmError(f"include cycle: {path}")
    seen.add(real)
    out: list[Line] = []
    try:
        raw = path.read_text()
    except FileNotFoundError:
        raise AsmError(f"file not found: {path}")
    for idx, raw_line in enumerate(raw.splitlines(), start=1):
        stripped = strip_comment(raw_line).rstrip()
        if not stripped.strip():
            continue
        text = stripped.strip()
        # handle .include
        if text.lower().startswith(".include"):
            rest = text[len(".include"):].strip()
            if not rest:
                raise AsmError("invalid .include", str(path), idx)
            # filename may be quoted or bare; spec says <file>
            if (rest.startswith('"') and rest.endswith('"')) or (rest.startswith("'") and rest.endswith("'")):
                inc_name = rest[1:-1]
            else:
                inc_name = rest
            if "\\" in inc_name:
                raise AsmError("invalid .include path", str(path), idx)
            if inc_name.startswith("/"):
                # absolute? spec says / is only valid folder separator; allow as-is
                inc_path = Path(inc_name)
            else:
                inc_path = path.parent / inc_name
            try:
                out.extend(read_source(inc_path, seen))
            except AsmError as e:
                if e.file is None:
                    e.file = str(path)
                    e.line = idx
                raise
            continue
        out.append(Line(str(path), idx, text))
    seen.remove(real)
    return out


@dataclass
class CodeItem:
    file: str
    line: int
    addr: int
    mnemonic: str
    opcode: int
    operand_expr: str | None
    source_text: str


@dataclass
class DataItem:
    file: str
    line: int
    addr: int
    expr: str
    source_text: str


def parse_const_expr(text: str, file: str, line: int) -> int:
    # const allows number expression without labels
    return parse_number_or_expr(text.strip(), None, file, line, allow_labels=False)


def _parse_addr_arg(arg: str, labels: dict[str, int], file: str, line: int) -> int:
    arg = arg.strip()
    if not arg:
        raise AsmError("invalid number", file, line)
    try:
        val = parse_int_token(arg, file, line)
    except AsmError:
        val = parse_number_or_expr(arg, labels, file, line, allow_labels=True)
    if val < 0 or val > 0xFFF:
        raise AsmError(f"address out of range: {val}", file, line)
    return val & WORD_MASK


def _try_parse_const(tok: str, file: str, line: int) -> int | None:
    try:
        val = parse_const_expr(tok, file, line)
    except AsmError:
        return None
    return val


def _resolve_expr(tok: str, labels: dict[str, int], file: str, line: int) -> int:
    return parse_number_or_expr(tok, labels, file, line, allow_labels=True)


def assemble(lines: list[Line]) -> tuple[dict[int, int], dict[int, CodeItem], dict[int, str]]:
    # returns (memory, code_items_by_addr, mem_kind_by_addr)
    labels: dict[str, int] = {}
    code_items: list[CodeItem] = []
    data_items: list[DataItem] = []
    mem_kind: dict[int, str] = {}  # addr -> 'code'/'data'
    unresolved: list[tuple[str, str, str, int]] = []  # (label, expr, file, line)

    def define_label(name: str, value: int, file: str, line: int) -> None:
        if name in labels:
            raise AsmError(f"duplicate label '{name}'", file, line)
        labels[name] = value & WORD_MASK

    # pass 1: collect labels and layout
    segment = "code"
    pc = 0
    for ln in lines:
        text = ln.text.strip()
        low = text.lower()
        if low == ".code" or low.startswith(".code "):
            segment = "code"
            arg = text[5:].strip()
            if arg:
                # origin may reference a known const label
                try:
                    pc = parse_int_token(arg, ln.file, ln.line) & WORD_MASK
                except AsmError:
                    pc = _parse_addr_arg(arg, labels, ln.file, ln.line)
            continue
        if low == ".data" or low.startswith(".data "):
            segment = "data"
            arg = text[5:].strip()
            if arg:
                try:
                    pc = parse_int_token(arg, ln.file, ln.line) & WORD_MASK
                except AsmError:
                    pc = _parse_addr_arg(arg, labels, ln.file, ln.line)
            continue
        if text.startswith('.'):
            raise AsmError(f"invalid directive '{text.split()[0]}'", ln.file, ln.line)

        if segment == "data":
            label, rest = split_code_line(text)
            if label is not None:
                if rest is None:
                    define_label(label, pc, ln.file, ln.line)
                    continue
                rest_low = rest.lower()
                if rest_low == ".data" or rest_low.startswith(".data "):
                    arg = rest[5:].strip()
                    addr = pc & WORD_MASK
                    if arg:
                        try:
                            addr = parse_int_token(arg, ln.file, ln.line) & WORD_MASK
                            if parse_int_token(arg, ln.file, ln.line) < 0 or parse_int_token(arg, ln.file, ln.line) > 0xFFF:
                                raise AsmError(f"address out of range: {arg}", ln.file, ln.line)
                        except AsmError:
                            # defer unresolved
                            unresolved.append((label, arg, ln.file, ln.line))
                            addr = None  # type: ignore
                    if addr is not None:
                        if addr < 0 or addr > 0xFFF:
                            raise AsmError(f"address out of range: {addr}", ln.file, ln.line)
                        define_label(label, addr, ln.file, ln.line)
                    continue
                rest_toks = tokenize_data(rest)
                if len(rest_toks) == 1:
                    const_val = _try_parse_const(rest_toks[0], ln.file, ln.line)
                    if const_val is not None:
                        check_word_range(const_val, ln.file, ln.line, "number out of range")
                        define_label(label, const_val & WORD_MASK, ln.file, ln.line)
                        continue
                    # maybe const label expression with forward ref
                    unresolved.append((label, rest_toks[0], ln.file, ln.line))
                    continue
                define_label(label, pc, ln.file, ln.line)
                for tok in rest_toks:
                    if pc > 0xFFF:
                        raise AsmError("address out of range", ln.file, ln.line)
                    data_items.append(DataItem(ln.file, ln.line, pc & WORD_MASK, tok, rest))
                    mem_kind.setdefault(pc & WORD_MASK, "data")
                    pc += 1
                continue
            for tok in tokenize_data(text):
                if pc > 0xFFF:
                    raise AsmError("address out of range", ln.file, ln.line)
                data_items.append(DataItem(ln.file, ln.line, pc & WORD_MASK, tok, text))
                mem_kind.setdefault(pc & WORD_MASK, "data")
                pc += 1
            continue

        # code segment
        label, rest = split_code_line(text)
        if label is not None:
            if rest is None:
                define_label(label, pc, ln.file, ln.line)
                continue
            rest_low = rest.lower()
            if rest_low == ".data" or rest_low.startswith(".data "):
                arg = rest[5:].strip()
                addr = pc & WORD_MASK
                if arg:
                    try:
                        n = parse_int_token(arg, ln.file, ln.line)
                        if n < 0 or n > 0xFFF:
                            raise AsmError(f"address out of range: {n}", ln.file, ln.line)
                        addr = n & WORD_MASK
                    except AsmError:
                        unresolved.append((label, arg, ln.file, ln.line))
                        addr = None  # type: ignore
                if addr is not None:
                    define_label(label, addr, ln.file, ln.line)
                continue
            rest_toks = tokenize_data(rest)
            if len(rest_toks) == 1:
                const_val = _try_parse_const(rest_toks[0], ln.file, ln.line)
                if const_val is not None:
                    check_word_range(const_val, ln.file, ln.line, "number out of range")
                    define_label(label, const_val & WORD_MASK, ln.file, ln.line)
                    continue
                # could be forward-ref const or could be instruction? no, single token after label
                # ambiguous: "label: FOO" where FOO is instruction with no arg or forward const
                # Prefer instruction if it's a known mnemonic
                if rest_toks[0].lower() in OP_TABLE:
                    define_label(label, pc, ln.file, ln.line)
                    # fall through to instruction parse
                else:
                    unresolved.append((label, rest_toks[0], ln.file, ln.line))
                    continue
            else:
                define_label(label, pc, ln.file, ln.line)
        else:
            if rest is None:
                continue
        # parse instruction
        assert rest is not None
        parts = rest.split(None, 1)
        mnem = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else None
        if mnem.startswith('.'):
            raise AsmError(f"invalid directive '{parts[0]}'", ln.file, ln.line)
        if mnem not in OP_TABLE:
            raise AsmError(f"invalid instruction '{parts[0]}'", ln.file, ln.line)
        takes_imm = arg is not None
        spec_map = OP_TABLE[mnem]
        if takes_imm not in spec_map:
            raise AsmError(f"invalid instruction/parameter for '{parts[0]}'", ln.file, ln.line)
        spec = spec_map[takes_imm]
        if pc > 0xFFF:
            raise AsmError("address out of range", ln.file, ln.line)
        code_items.append(CodeItem(ln.file, ln.line, pc & WORD_MASK, parts[0], spec.opcode, arg, rest))
        mem_kind.setdefault(pc & WORD_MASK, "code")
        pc += 1
        if arg is not None:
            if pc > 0xFFF:
                raise AsmError("address out of range", ln.file, ln.line)
            mem_kind.setdefault(pc & WORD_MASK, "code")
            pc += 1
        if pc > 0x1000:
            raise AsmError("address out of range", ln.file, ln.line)

    # resolve deferred labels
    for _ in range(len(unresolved) + 1):
        progress = False
        remaining = []
        for name, expr, file, line in unresolved:
            try:
                val = _resolve_expr(expr, labels, file, line)
            except AsmError:
                remaining.append((name, expr, file, line))
                continue
            check_word_range(val, file, line, "number out of range")
            if name in labels:
                raise AsmError(f"duplicate label '{name}'", file, line)
            labels[name] = val & WORD_MASK
            progress = True
        unresolved = remaining
        if not unresolved:
            break
        if not progress:
            name, expr, file, line = unresolved[0]
            # will raise undefined label / invalid
            _resolve_expr(expr, labels, file, line)
            raise AsmError(f"undefined label in '{expr}'", file, line)
    if unresolved:
        name, expr, file, line = unresolved[0]
        _resolve_expr(expr, labels, file, line)

    # pass 2
    memory: dict[int, int] = {}

    def place(addr: int, value: int, kind: str, file: str, line: int) -> None:
        if addr < 0 or addr > 0xFFF:
            raise AsmError("address out of range", file, line)
        if addr in memory:
            raise AsmError(f"address overlap at 0x{addr:03X}", file, line)
        memory[addr] = value & WORD_MASK
        mem_kind.setdefault(addr, kind)

    for it in data_items:
        val = parse_number_or_expr(it.expr, labels, it.file, it.line, allow_labels=True)
        check_word_range(val, it.file, it.line, "number out of range")
        place(it.addr, val & WORD_MASK, "data", it.file, it.line)

    code_info: dict[int, CodeItem] = {}
    for it in code_items:
        place(it.addr, it.opcode, "code", it.file, it.line)
        code_info[it.addr] = it
        if it.operand_expr is not None:
            val = parse_number_or_expr(it.operand_expr, labels, it.file, it.line, allow_labels=True)
            check_word_range(val, it.file, it.line, "number out of range")
            place(it.addr + 1, val & WORD_MASK, "code", it.file, it.line)

    return memory, code_info, mem_kind

    # pass 2
    memory: dict[int, int] = {}

    def place(addr: int, value: int, kind: str, file: str, line: int) -> None:
        if addr < 0 or addr > 0xFFF:
            raise AsmError("address out of range", file, line)
        if addr in memory:
            raise AsmError(f"address overlap at 0x{addr:03X}", file, line)
        memory[addr] = value & WORD_MASK
        mem_kind.setdefault(addr, kind)

    for it in data_items:
        val = parse_number_or_expr(it.expr, labels, it.file, it.line, allow_labels=True)
        check_word_range(val, it.file, it.line, "number out of range")
        place(it.addr, val & WORD_MASK, "data", it.file, it.line)

    code_info: dict[int, CodeItem] = {}
    for it in code_items:
        place(it.addr, it.opcode, "code", it.file, it.line)
        code_info[it.addr] = it
        if it.operand_expr is not None:
            val = parse_number_or_expr(it.operand_expr, labels, it.file, it.line, allow_labels=True)
            check_word_range(val, it.file, it.line, "number out of range")
            place(it.addr + 1, val & WORD_MASK, "code", it.file, it.line)

    return memory, code_info, mem_kind

    # pass 2
    memory: dict[int, int] = {}
    code_info: dict[int, CodeItem] = {}
    data_info: dict[int, tuple[str, int, int]] = {}

    def place(addr: int, value: int, kind: str, file: str, line: int) -> None:
        if addr < 0 or addr > 0xFFF:
            raise AsmError("address out of range", file, line)
        if addr in memory:
            raise AsmError(f"address overlap at 0x{addr:03X}", file, line)
        memory[addr] = value & WORD_MASK
        mem_kind[addr] = kind

    # place data
    for it in data_items:
        val = parse_number_or_expr(it.expr, labels, it.file, it.line, allow_labels=True)
        check_word_range(val, it.file, it.line, "number out of range")
        place(it.addr, val & WORD_MASK, "data", it.file, it.line)
        data_info[it.addr] = (it.expr, it.file, it.line)

    # place code
    for it in code_items:
        place(it.addr, it.opcode, "code", it.file, it.line)
        code_info[it.addr] = it
        if it.operand_expr is not None:
            val = parse_number_or_expr(it.operand_expr, labels, it.file, it.line, allow_labels=True)
            check_word_range(val, it.file, it.line, "number out of range")
            place(it.addr + 1, val & WORD_MASK, "code", it.file, it.line)

    return memory, code_info, mem_kind


def collect_output(memory: dict[int, int], mem_kind: dict[int, str]) -> tuple[list[int], int, int]:
    if not memory:
        return [], 0, -1
    lo = min(memory)
    hi = max(memory)
    out = []
    for addr in range(lo, hi + 1):
        if addr in memory:
            out.append(memory[addr] & WORD_MASK)
        else:
            # gaps filled with NOP (0x000) in code regions and 0x000 in data regions
            kind = "data"
            for a in range(addr - 1, lo - 1, -1):
                if a in mem_kind:
                    kind = mem_kind[a]
                    break
            out.append(NOP if kind == "code" else 0x000)
    return out, lo, hi


def encode_12bp(words: list[int]) -> bytes:
    out = bytearray()
    # pad to even
    padded = list(words)
    if len(padded) % 2 == 1:
        padded.append(NOP)
    for i in range(0, len(padded), 2):
        w0 = padded[i] & WORD_MASK
        w1 = padded[i + 1] & WORD_MASK
        b0 = (w0 >> 4) & 0xFF
        b1 = ((w0 & 0xF) << 4) | ((w1 >> 8) & 0xF)
        b2 = w1 & 0xFF
        out.extend([b0, b1, b2])
    return bytes(out)


def encode_unpacked(words: list[int]) -> bytes:
    out = bytearray()
    for w in words:
        w &= WORD_MASK
        high_mid = (w >> 4) & 0xFF
        low_nibble_high = (w & 0xF) << 4
        out.extend([high_mid, low_nibble_high])
    return bytes(out)


def format_human(memory: dict[int, int], mem_kind: dict[int, str], code_info: dict[int, CodeItem], source_lines: dict[tuple[str,int], str]) -> str:
    if not memory:
        return ""
    lo = min(memory)
    hi = max(memory)
    lines_out = []
    addr = lo
    while addr <= hi:
        if addr in code_info:
            it = code_info[addr]
            word = memory.get(addr, NOP)
            if it.operand_expr is not None:
                operand = memory.get(addr + 1, 0)
                prefix = f"0x{word:03X} 0x{operand:03X}"
                # pad to horiz 12
                pad = " " * max(1, 12 - len(prefix))
                lines_out.append(f"{prefix}{pad}; @0x{addr:03X} {it.source_text}")
                addr += 2
                continue
            else:
                prefix = f"0x{word:03X}"
                pad = " " * max(1, 12 - len(prefix))
                lines_out.append(f"{prefix}{pad}; @0x{addr:03X} {it.source_text}")
                addr += 1
                continue
        # data (or gap/orphan)
        # gather up to 16 contiguous words that are not code-instruction starts
        chunk_addrs = []
        a = addr
        while a <= hi and len(chunk_addrs) < 16:
            if a in code_info:
                break
            # if this is an operand of a previous code instruction, it should have been skipped; but be safe
            chunk_addrs.append(a)
            a += 1
        if not chunk_addrs:
            # should not happen
            addr += 1
            continue
        words = []
        for ca in chunk_addrs:
            if ca in memory:
                words.append(memory[ca])
            else:
                kind = "data"
                for p in range(ca - 1, lo - 1, -1):
                    if p in mem_kind:
                        kind = mem_kind[p]
                        break
                words.append(NOP if kind == "code" else 0x000)
        line = " ".join(f"0x{w:03X}" for w in words)
        line += f" ; @0x{chunk_addrs[0]:03X}"
        lines_out.append(line)
        addr = chunk_addrs[-1] + 1
    return "\n".join(lines_out) + ("\n" if lines_out else "")


def default_output_name(source: Path, mode: str) -> Path:
    # $source means filename of source file excluding extension
    base = source.with_suffix("")
    if mode == "12bp":
        return base.with_name(base.name + ".o")
    if mode == "unpacked":
        return base.with_name(base.name + ".o.unpacked")
    if mode == "human":
        return base.with_name(base.name + ".o.s")
    raise ValueError(mode)


def usage() -> str:
    return "usage: e65_a.py <source> [--12bp|--unpacked|--human] [output]"


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(usage(), file=sys.stderr)
        return 2
    source = Path(argv[1])
    mode = "12bp"
    out_name: str | None = None
    args = argv[2:]
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--12bp", "--unpacked", "--human"):
            mode = a[2:]
            i += 1
            if i < len(args) and not args[i].startswith("--"):
                out_name = args[i]
                i += 1
            continue
        if a.startswith("--"):
            print(f"unknown option: {a}", file=sys.stderr)
            return 2
        # positional output without flag
        if out_name is None:
            out_name = a
            i += 1
        else:
            print(usage(), file=sys.stderr)
            return 2
    out_path = Path(out_name) if out_name else default_output_name(source, mode)

    try:
        lines = read_source(source)
        memory, code_info, mem_kind = assemble(lines)
        words, lo, hi = collect_output(memory, mem_kind) if memory else ([], 0, -1)
        if mode == "12bp":
            data = encode_12bp(words)
            out_path.write_bytes(data)
        elif mode == "unpacked":
            data = encode_unpacked(words)
            out_path.write_bytes(data)
        elif mode == "human":
            text = format_human(memory, mem_kind, code_info, {})
            out_path.write_text(text)
        else:
            print(f"unknown mode: {mode}", file=sys.stderr)
            return 2
    except AsmError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
