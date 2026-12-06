import e65

for i in e65.ops:
    high_nibble = (i & 0xF0) >> 4
    low_nibble = i & 0x0F
    inst = opcode_to_instruction.get(i)
    print(f"0x{i:02x} ({high_nibble:x}/{low_nibble:x}): {inst.name if inst else None}")
