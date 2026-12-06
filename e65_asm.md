% e65 Asm

## Basics

- **Opcodes/Instructions** - refer to e65/instructions.py
- 12 bit words
- 12 bit instructions

## Instruction -> Opcode

- A `?` suffix means the opcode where Consume = False
- A value following an instruction means use the two operand version

### Examples of opcodes

`SUB` - 0x304
`SUB 0x10` - 0x305 0x010
`SUB?` - 0x306
`SUB? 0x10` 0x307 0x010

### Special Cases

- `CALL` is `JMP` with the Save Address bit 'true'
- `CALLR` is `JMP` with the Save Address bit 'true', and the Jump Destination bit 'relative'

## Assembler 

- Comment defined as everything including/following `;`
- Number without prefix - decimal. Number with 0x prefix - hexidecimal. Number with 0b prefix - binary.
- Any negative number is twos complement, and prefixed by `-`. Any positive number is optionally prefixed by `+`

### Label
- Must start with a letter
- Label may be used just by using the name
- Label may be modified at assembly time with ` <+|-|*> <number>` following the label - which adds or removes that many words from the position being referenced. Whitespace is optional. Multiple may be used. Precedence is left to right.
- Forward references may be used

#### Code
- Label for jump defined as `<label>:` - case sensitive
- Label always explicitly evaluates to the location in memory of the following instruction, regardless of how it is used

#### Const
- Label for const defined as `<label>: <number>`
- Label always used explictly

#### Memory
- Label for memory location defined as `<label>: .data [address]`
- Const label may be used where location is known beforehand

### Code segment

Any code segment is assembled

### Data segment

Any data segment is a series of numbers (in any valid number format) that is put directly in the output, separated by any whitespace.

Comments are still valid.

### Assembler meta instructions

`.code [address]` - Treat following as code, starting at memory location `address` if specified
`.data [address]` - Treat following as data, starting at memory location `address` if specified
`.include <file>` - Include the file at this point in the file. `/` is the only valid folder separator.

## Output

### Specifying

`$source` means filename of source file excluding extension

- (no args) - 12 bit packed - outputs to `$source.o`
- `--12bp [filename]` outputs 12 bit packed to `filename` or `$source.o`
- `--unpacked [filename]` outputs unpacked to `filename` or `$source.o.unpacked`
- `--human [filename]` outputs human readable to `filename` or `$source.o.s`

### 12 bit Packed

- Binary
- 8 bit bytes, packed 2 words into 3 bytes
- Fill any unused words with `NOP`

### Unpacked

- Binary
- 8 bit bytes, high and mid nibble in byte 0, low nibble in high nibble of byte 1, 0b0000 in the low nibble
- Fill any unused words with `NOP`

### Human Readable Text

- Text, in a valid `.data` format

#### Code

Outputs one line per instruction in the following format.

- Opcode as hex in 0x000 format
- Param (if present) as hex in 0x000 format
- Pad with spaces to horiz 12
- Comment `; @0x000 <Instruction>` with the @ string being the instruction's position in memory, instruction being the instruction as written

#### Data

- Output 16 words per line
- 0x000 format for each word, space separated
- Comment afterwards with `; @0x000` for the address of word 0 in the line
