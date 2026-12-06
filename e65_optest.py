import e65

for i in e65.ops:
    high_nibble = (i & 0xF0) >> 4
    low_nibble = i & 0x0F
    print(f"0x{i:02x} ({high_nibble:x}/{low_nibble:x})")
