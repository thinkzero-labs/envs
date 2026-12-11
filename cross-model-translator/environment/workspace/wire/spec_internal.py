# Internal protocol note (absent from counterpart):
# 2-byte big-endian header:
#   bits 15..12 -> version (4 bits)
#   bits 11..4  -> channel (8 bits: low nibble of byte 0 << 4 | high nibble of byte 1)
#   bits  3..0  -> flags   (4 bits)
# Frames shorter than 2 bytes must raise ValueError.
