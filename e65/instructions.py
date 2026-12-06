from enum import Enum, auto
from itertools import product


class Source(Enum):
    stack = 0x00
    immediate = 0x01


class Consume(Enum):
    true = 0x000
    false = 0x002


class JumpDestination(Enum):
    absolute = 0x000
    relative = 0x004


class SaveAddress(Enum):
    false = 0x000
    true = 0x008


class StackOperation(Enum):
    push = 0x004
    pop = 0x008
    peek = 0x010
    poke = 0x020


class ArithmeticOperation(Enum):
    add = 0x000
    sub = 0x004
    mul = 0x008
    div = 0x00C


class LogicOperation(Enum):
    _not = 0x000
    _and = 0x004
    _or = 0x008
    _x0or = 0x00C


class BitOperation(Enum):
    shl = 0x000
    shr = 0x001


class ComparisonResult(Enum):
    eq = 0x00
    gt = 0x01
    lt = 0x02
    ne = 0x03


# S0 = top of stack
# S1 = next in stack etc
class Instruction(Enum):
    NOP = 0
    PUSH = auto()  # Push a value on the stack
    POP = auto()  # Pop a value from the stack
    SWP = auto()  # Swap S0 and S1
    PEEK = auto()  # Push a value on the stack
    POKE = auto()  # Pop a value from the stack
    JMP = auto()  # Jump to an address
    GOSUB = auto()  # Jump, storing return address on the stack
    CMP = (
        auto()
    )  # Compare S0 and S1 on the stack, returning flags for Equal, Greater Than, Less Than
    ADD = auto()  # Add S0 and S1
    SUB = auto()  # Sub S1 from S0
    MUL = auto()  # Mul S0 with S1
    DIV = auto()  # Divide S0 by S1, pushing int result to S0, and modulo to S1
    AND = auto()  # Bitwise AND of S0 and S1
    OR = auto()  # Bitwise OR of S0 and S1
    XOR = auto()  # Bitwise XOR of S0 and S1
    NOT = auto()  # Bitwise NOT
    SHL = auto()  # Bitshift S0 left by S1/immediate
    SHR = auto()  # Bitshift S0 right by S1/immediate


# Python 3.15 - make readonly
instruction_high = {
    Instruction.NOP: 0x00,
    Instruction.PUSH: 0x00,
    Instruction.POP: 0x00,
    Instruction.PEEK: 0x10,
    Instruction.POKE: 0x10,
    Instruction.JMP: 0x20,
    Instruction.GOSUB: 0x20,
    Instruction.CMP: 0x20,
    Instruction.ADD: 0x30,
    Instruction.SUB: 0x30,
    Instruction.MUL: 0x30,
    Instruction.DIV: 0x30,
    Instruction.NOT: 0x40,
    Instruction.AND: 0x40,
    Instruction.OR: 0x40,
    Instruction.XOR: 0x40,
    Instruction.SHL: 0x50,
    Instruction.SHR: 0x50,
}


def _enum_combinatorial(high: int, *enums: type[Enum]) -> list[int]:
    if not enums:
        return [high]
    return [high + sum(member.value for member in combo) for combo in product(*enums)]


# Python 3.15 - make Readonly
ops = [
    0x00,  # NOP
    *_enum_combinatorial(
        instruction_high[Instruction.PUSH] + StackOperation.push.value, Source, Consume
    ),
    instruction_high[Instruction.POP] + StackOperation.pop.value,
    *_enum_combinatorial(
        instruction_high[Instruction.PEEK] + StackOperation.peek.value, Source, Consume
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.POKE] + StackOperation.poke.value, Source, Consume
    ),
    *_enum_combinatorial(
        instruction_high[Instruction.JMP], Source, JumpDestination, SaveAddress
    ),
]

# Check for no clashes
print(ops)
assert len(set(ops)) == len(ops)
