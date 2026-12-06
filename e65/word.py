from __future__ import annotations

from enum import Enum

__all__ = ["AccessMode", "Word"]


class AccessMode(Enum):
    U16 = "u16"
    I16 = "i16"
    U8_HIGH = "u8_high"
    U8_LOW = "u8_low"
    I8_HIGH = "i8_high"
    I8_LOW = "i8_low"


def _mask16(value: int) -> int:
    return value & 0xFFFF


def _mask8(value: int) -> int:
    return value & 0xFF


def _to_i8(value: int) -> int:
    value &= 0xFF
    return value - 0x100 if value & 0x80 else value


def _from_i8(value: int) -> int:
    return int(value) & 0xFF


def _to_i16(value: int) -> int:
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def _from_i16(value: int) -> int:
    return int(value) & 0xFFFF


def _as_int(value: "Word | int") -> int:
    if isinstance(value, Word):
        return value.u16
    return int(value)


class Word:
    __slots__ = ("_",)

    def __init__(self, value: int = 0) -> None:
        self._ = _mask16(value)

    @property
    def u16(self) -> int:
        return self._

    @u16.setter
    def u16(self, value: int) -> None:
        self._ = _mask16(value)

    @property
    def i16(self) -> int:
        return _to_i16(self._)

    @i16.setter
    def i16(self, value: int) -> None:
        self._ = _from_i16(value)

    @property
    def u8_high(self) -> int:
        return (self._ >> 8) & 0xFF

    @u8_high.setter
    def u8_high(self, value: int) -> None:
        self._ = (( _mask8(value) << 8) | (self._ & 0x00FF)) & 0xFFFF

    @property
    def u8_low(self) -> int:
        return self._ & 0xFF

    @u8_low.setter
    def u8_low(self, value: int) -> None:
        self._ = ((self._ & 0xFF00) | _mask8(value)) & 0xFFFF

    @property
    def i8_high(self) -> int:
        return _to_i8(self.u8_high)

    @i8_high.setter
    def i8_high(self, value: int) -> None:
        self.u8_high = _from_i8(value)

    @property
    def i8_low(self) -> int:
        return _to_i8(self.u8_low)

    @i8_low.setter
    def i8_low(self, value: int) -> None:
        self.u8_low = _from_i8(value)


    def _get_by_mode(self, mode: AccessMode) -> int:
        return {
            AccessMode.U16: self.u16,
            AccessMode.I16: self.i16,
            AccessMode.U8_HIGH: self.u8_high,
            AccessMode.U8_LOW: self.u8_low,
            AccessMode.I8_HIGH: self.i8_high,
            AccessMode.I8_LOW: self.i8_low,
        }[mode]

    def _set_by_mode(self, mode: AccessMode, value: int) -> None:
        if mode == AccessMode.U16:
            self.u16 = value
        elif mode == AccessMode.I16:
            self.i16 = value
        elif mode == AccessMode.U8_HIGH:
            self.u8_high = value
        elif mode == AccessMode.U8_LOW:
            self.u8_low = value
        elif mode == AccessMode.I8_HIGH:
            self.i8_high = value
        elif mode == AccessMode.I8_LOW:
            self.i8_low = value
        else:
            raise ValueError(f"Unsupported mode: {mode}")

    def _coerce_operand(self, other: "Word | int", mode: AccessMode) -> int:
        raw = _as_int(other)
        if mode in (AccessMode.U16, AccessMode.U8_HIGH, AccessMode.U8_LOW):
            bits = 16 if mode == AccessMode.U16 else 8
            return raw & ((1 << bits) - 1)
        if mode == AccessMode.I16:
            return _to_i16(raw)
        # i8 modes
        return _to_i8(raw)

    def _store_result(self, value: int, mode: AccessMode) -> "Word":
        if mode == AccessMode.U16:
            self.u16 = value
        elif mode == AccessMode.I16:
            self.i16 = value
        elif mode == AccessMode.U8_HIGH:
            self.u8_high = value
        elif mode == AccessMode.U8_LOW:
            self.u8_low = value
        elif mode == AccessMode.I8_HIGH:
            self.i8_high = value
        elif mode == AccessMode.I8_LOW:
            self.i8_low = value
        else:
            raise ValueError(f"Unsupported mode: {mode}")
        return self

    def _binary_op(self, other: "Word | int", mode: AccessMode, op: str) -> "Word":
        left = self._get_by_mode(mode)
        right = self._coerce_operand(other, mode)
        if op == "add":
            result = left + right
        elif op == "sub":
            result = left - right
        elif op == "mul":
            result = left * right
        elif op == "div":
            if right == 0:
                raise ZeroDivisionError("division by zero")
            # integer division with truncation toward zero
            result = int(left / right)
        elif op == "mod":
            if right == 0:
                raise ZeroDivisionError("integer modulo by zero")
            # modulo consistent with truncation-toward-zero division
            result = left - int(left / right) * right
        else:
            raise ValueError(f"Unsupported op: {op}")
        return self._store_result(result, mode)

    def _shift_op(self, other: "Word | int", mode: AccessMode, op: str) -> "Word":
        left = self._get_by_mode(mode)
        shift = _as_int(other)
        if shift < 0:
            raise ValueError("negative shift count")
        width = 16 if mode in (AccessMode.U16, AccessMode.I16) else 8
        mask = (1 << width) - 1
        # shifts operate on bit patterns; lossiness comes from fixed-width masking
        left_bits = left & mask
        if op == "shl":
            result = (left_bits << shift) & mask
        elif op == "shr":
            result = (left_bits >> shift) & mask
        else:
            raise ValueError(f"Unsupported shift op: {op}")

        if mode in (AccessMode.I16, AccessMode.I8_HIGH, AccessMode.I8_LOW):
            # store signed bit pattern back into lane/word
            if width == 16:
                result = _to_i16(result)
            else:
                result = _to_i8(result)
        return self._store_result(result, mode)

    def add(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._binary_op(other, mode, "add")

    def sub(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._binary_op(other, mode, "sub")

    def mul(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._binary_op(other, mode, "mul")

    def div(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._binary_op(other, mode, "div")

    def mod(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._binary_op(other, mode, "mod")

    def shl(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._shift_op(other, mode, "shl")

    def shr(self, other: "Word | int", mode: AccessMode = AccessMode.U16) -> "Word":
        return self._shift_op(other, mode, "shr")

    def __repr__(self) -> str:
        return f"Word(u16=0x{self._:04X})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Word):
            return self._ == other._value
        if isinstance(other, int):
            return self._ == _mask16(other)
        return NotImplemented
