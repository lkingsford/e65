from enum import Enum, auto


class Source(Enum):
    stack = 0x00
    immediate = 0x01


class Condition(Enum):
    eq = 0x00
    gt = 0x01
    lt = 0x02
    ne = 0x03


class JumpDestination(Enum):
    absolute = 0x00
    relative = 0x02


class SaveAddress(Enum):
    false = 0x00
    true = 0x04


class StackOperation(Enum):
    push = 0x00
    pop = 0x02
    peek = 0x04
    poke = 0x06


class ArithmeticOperation(Enum):
    add = 0x00
    sub = 0x02
    mul = 0x04
    div = 0x06


class LogicOperation(Enum):
    _not = 0x00
    _and = 0x02
    _or = 0x04
    _xor = 0x06


class BitOperation(Enum):
    shl = 0x00
    shr = 0x01


# S0 = top of stack
# S1 = next in stack etc
class Instruction(Enum):
    NOP = 0
    PUSH = auto()  # Push a value on the stack
    POP = auto()  # Pop a value from the stack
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
    Instruction.PEEK: 0x10,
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

# Python 3.15 - make readonly
ops = [
    Instruction.NOP.value,
    Instruction.PUSH.value + Source.stack.value,
    Instruction.PUSH.value + Source.immediate.value,
]
