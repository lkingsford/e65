from __future__ import annotations

from e65.instructions import (
    ArithmeticOperation,
    BitOperation,
    ComparisonResult,
    ConditionalJump,
    Consume,
    Instruction,
    JumpDestination,
    LogicOperation,
    SaveAddress,
    Source,
    StackOperation,
    instruction_high,
)


def _fmt(name: str, *, immediate: bool = False, consume: bool = True, relative: bool = False) -> str:
    out = name
    if immediate:
        out += "!"
    if relative:
        out += "$"
    if not consume:
        out += "?"
    return out


def build_opcode_map() -> dict[int, str]:
    m: dict[int, str] = {}

    def add(code: int, label: str) -> None:
        if code in m:
            raise ValueError(f"duplicate opcode 0x{code:03X}: {m[code]} vs {label}")
        m[code] = label

    add(instruction_high[Instruction.NOP], "NOP")
    add(instruction_high[Instruction.SWP], "SWP")

    # PUSH / POP
    for src in Source:
        for cons in Consume:
            add(
                instruction_high[Instruction.PUSH] + StackOperation.push.value + src.value + cons.value,
                _fmt("PUSH", immediate=(src == Source.immediate), consume=(cons == Consume.true)),
            )
    for cons in Consume:
        add(
            instruction_high[Instruction.POP] + StackOperation.pop.value + cons.value,
            _fmt("POP", consume=(cons == Consume.true)),
        )

    # PEEK / POKE
    for cons in Consume:
        add(
            instruction_high[Instruction.PEEK] + StackOperation.peek.value + cons.value,
            _fmt("PEEK", consume=(cons == Consume.true)),
        )
    for src in Source:
        for cons in Consume:
            add(
                instruction_high[Instruction.POKE] + StackOperation.poke.value + src.value + cons.value,
                _fmt("POKE", immediate=(src == Source.immediate), consume=(cons == Consume.true)),
            )

    # JMP / GOSUB
    for src in Source:
        for dest in JumpDestination:
            for save in SaveAddress:
                name = "GOSUB" if save == SaveAddress.true else "JMP"
                add(
                    instruction_high[Instruction.JMP] + src.value + dest.value + save.value,
                    _fmt(
                        name,
                        immediate=(src == Source.immediate),
                        relative=(dest == JumpDestination.relative),
                    ),
                )

    # CMP (same high as conditional jumps)
    for src in Source:
        add(
            instruction_high[Instruction.CMP] + src.value,
            _fmt("CMP", immediate=(src == Source.immediate)),
        )

    # Conditional jumps (own opcodes, same high nibble as CMP)
    for cond in ConditionalJump:
        for cons in Consume:
            name = cond.name  # JEQ/JNE/JGT/JGE/JLT/JLE
            add(
                instruction_high[Instruction.CMP] + cond.value + cons.value,
                _fmt(name, consume=(cons == Consume.true)),
            )

    # Arithmetic
    for op, name in [
        (ArithmeticOperation.add, "ADD"),
        (ArithmeticOperation.sub, "SUB"),
        (ArithmeticOperation.mul, "MUL"),
        (ArithmeticOperation.div, "DIV"),
    ]:
        for src in Source:
            for cons in Consume:
                add(
                    instruction_high[Instruction[name]] + op.value + src.value + cons.value,
                    _fmt(name, immediate=(src == Source.immediate), consume=(cons == Consume.true)),
                )

    # Logic
    add(instruction_high[Instruction.NOT] + LogicOperation._not.value, "NOT")
    for op, name in [
        (LogicOperation._and, "AND"),
        (LogicOperation._or, "OR"),
        (LogicOperation._xor, "XOR"),
    ]:
        for src in Source:
            for cons in Consume:
                add(
                    instruction_high[Instruction[name]] + op.value + src.value + cons.value,
                    _fmt(name, immediate=(src == Source.immediate), consume=(cons == Consume.true)),
                )

    # Bit shifts
    for op, name in [(BitOperation.shl, "SHL"), (BitOperation.shr, "SHR")]:
        for cons in Consume:
            add(
                instruction_high[Instruction[name]] + op.value + cons.value,
                _fmt(name, consume=(cons == Consume.true)),
            )

    return m


def render_markdown_table(op_map: dict[int, str]) -> str:
    # 16 rows (high nibble 0x0-0xF) x 16 columns (middle nibble 0x0-0xF)
    # Each cell lists low-nibble entries as "l:NAME" when multiple, or just NAME.
    # This keeps the 2D high x (mid/low) structure readable in markdown.
    headers = ["hi\\mid"] + [f"x{m:X}_" for m in range(16)]
    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for hi in range(16):
        row = [f"**{hi:X}x**"]
        for mid in range(16):
            entries = []
            for lo in range(16):
                code = (hi << 8) | (mid << 4) | lo
                if code in op_map:
                    entries.append((lo, op_map[code]))
            if not entries:
                cell = ""
            elif len(entries) == 1:
                lo, name = entries[0]
                # show low nibble only when nonzero to hint param bits
                cell = name if lo == 0 else f"{name} ({lo:X})"
            else:
                cell = "<br>".join(f"{lo:X}:{name}" for lo, name in entries)
            row.append(cell)
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def render_markdown_table_full(op_map: dict[int, str]) -> str:
    # Alternate: 16 rows (high nibble) x 24 columns (mid-low 0x00..0x17)
    headers = ["hi\\ml"] + [f"{c:02X}" for c in range(0x18)]
    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for hi in range(16):
        row = [f"**{hi:X}**"]
        for ml in range(0x18):
            code = (hi << 8) | ml
            row.append(op_map.get(code, ""))
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def main() -> None:
    op_map = build_opcode_map()
    # Print the 16x16 (high x middle) table with low-nibble details.
    print("# e65 opcode map")
    print()
    print("Vertical: high nibble. Horizontal: middle nibble. Low nibble shown in cells.")
    print()
    print(render_markdown_table(op_map))
    print()
    # Also emit a compact flat listing for unambiguous reference.
    print("## Flat listing")
    print()
    print("| Opcode | Instruction |")
    print("| --- | --- |")
    for code in sorted(op_map):
        print(f"| 0x{code:03X} | {op_map[code]} |")


if __name__ == "__main__":
    main()
