from enum import Enum, auto
from itertools import product


class Source(Enum):
    stack = 0x000
    immediate = 0x001


class Consume(Enum):
    true = 0x000  # consuming (default)
    false = 0x002  # '?' suffix in assembly (non-consuming)


class JumpDestination(Enum):
    absolute = 0x000
    relative = 0x004


class SaveAddress(Enum):
    false = 0x000
    true = 0x008


class StackOperation(Enum):
    push = 0x004
    pop = 0x008


class MemoryOperation(Enum):
    peek = 0x004
    poke = 0x008


class ArithmeticOperation(Enum):
    add = 0x000
    sub = 0x004
    mul = 0x008
    div = 0x00C


class LogicOperation(Enum):
    _not = 0x000
    _and = 0x004
    _or = 0x008
    _xor = 0x00C


class BitOperation(Enum):
    shl = 0x000
    shr = 0x004


class ComparisonResult(Enum):
    eq = 0x000
    gt = 0x001
    lt = 0x002
    ne = 0x004


class ConditionalJump(Enum):
    jeq = 0x008
    jne = 0x00C
    jgt = 0x010
    jge = 0x014
    jlt = 0x018
    jle = 0x01C


class Instruction(Enum):
    NOP = 0
    PUSH = auto()
    POP = auto()
    SWP = auto()
    PEEK = auto()
    POKE = auto()
    JMP = auto()
    JMPR = auto()  # relative JMP (JumpDestination.relative)
    CALL = auto()
    CALLR = auto()  # relative CALL (SaveAddress.true + JumpDestination.relative)
    CMP = auto()
    JEQ = auto()
    JNE = auto()
    JGT = auto()
    JGE = auto()
    JLT = auto()
    JLE = auto()
    ADD = auto()
    SUB = auto()
    MUL = auto()
    DIV = auto()
    SIGN = auto()
    AND = auto()
    OR = auto()
    XOR = auto()
    NOT = auto()
    SHL = auto()
    SHR = auto()


instruction_high = {
    # Technically, some of these aren't the high nibble - but it's more to make it tidy than be perfect
    Instruction.NOP: 0x000,
    Instruction.SWP: 0x001,
    Instruction.SIGN: 0x00C,
    Instruction.PUSH: 0x000,
    Instruction.POP: 0x000,
    Instruction.PEEK: 0x100,
    Instruction.POKE: 0x100,
    Instruction.JMP: 0x200,
    Instruction.JMPR: 0x200,
    Instruction.CALL: 0x200,
    Instruction.CALLR: 0x200,
    Instruction.CMP: 0x220,
    Instruction.JEQ: 0x220,
    Instruction.JNE: 0x220,
    Instruction.JGT: 0x220,
    Instruction.JGE: 0x220,
    Instruction.JLT: 0x220,
    Instruction.JLE: 0x220,
    Instruction.ADD: 0x300,
    Instruction.SUB: 0x300,
    Instruction.MUL: 0x300,
    Instruction.DIV: 0x300,
    Instruction.NOT: 0x400,
    Instruction.AND: 0x400,
    Instruction.OR: 0x400,
    Instruction.XOR: 0x400,
    Instruction.SHL: 0x500,
    Instruction.SHR: 0x500,
}


def _enum_combinatorial(base: int, *enums: type[Enum]) -> list[int]:
    if not enums:
        return [base]
    return [base + sum(member.value for member in combo) for combo in product(*enums)]


ops = [
    instruction_high[Instruction.NOP],
    instruction_high[Instruction.SWP],
    *_enum_combinatorial(instruction_high[Instruction.SIGN], Source, Consume),
    *_enum_combinatorial(
        instruction_high[Instruction.PUSH] + StackOperation.push.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.POP] + StackOperation.pop.value,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.PEEK] + MemoryOperation.peek.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.POKE] + MemoryOperation.poke.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.JMP],
        Source,
        JumpDestination,
        SaveAddress,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.CMP],
        Source,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.CMP],
        ConditionalJump,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.ADD] + ArithmeticOperation.add.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.SUB] + ArithmeticOperation.sub.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.MUL] + ArithmeticOperation.mul.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.DIV] + ArithmeticOperation.div.value,
        Source,
        Consume,
    ),
    instruction_high[Instruction.NOT] + LogicOperation._not.value,
    *_enum_combinatorial(
        instruction_high[Instruction.AND] + LogicOperation._and.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.OR] + LogicOperation._or.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.XOR] + LogicOperation._xor.value,
        Source,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.SHL] + BitOperation.shl.value,
        Consume,
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.SHR] + BitOperation.shr.value,
        Consume,
    ),
]

assert len(set(ops)) == len(ops)
