import struct,pathlib
raw=pathlib.Path("first.bytes").read_bytes()
def num(at):return struct.unpack_from("<i",raw,at)[0]
def after(at):return at+4+num(at)
bones=num(4);i=8
for _ in range(bones):i=after(i)
start=i;i+=4
assert num(start)==10
for _ in range(8):
 i=after(i)
 i+=4+num(i)*(9+(bones+2)*4)*4
assert raw[i+4:i+6]==b'11'
pathlib.Path('GameTest/Assets/Characters/Locomotion/Kettle.bytes').write_bytes(raw[:start]+struct.pack('<i',8)+raw[start+4:i])
print(bones,i)