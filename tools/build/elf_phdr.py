"""Describe the relocated program-header table to Android's in-memory loader."""
import struct
def fix(path):
 raw=bytearray(path.read_bytes())
 assert raw[:5]==b'\x7fELF\x02'
 offset=struct.unpack_from('<Q',raw,32)[0]
 size,count=struct.unpack_from('<HH',raw,54)
 assert size==56
 headers=[struct.unpack_from('<IIQQQQQQ',raw,offset+i*size) for i in range(count)]
 assert not any(h[0]==6 for h in headers)
 length=(count+1)*size
 load=next(h for h in headers if h[0]==1 and h[2]<=offset and offset+length<=h[2]+h[5])
 assert not any(raw[offset+count*size:offset+length])
 address=load[3]+offset-load[2]
 headers.insert(0,(6,4,offset,address,address,length,length,8))
 for i,h in enumerate(headers):struct.pack_into('<IIQQQQQQ',raw,offset+i*size,*h)
 struct.pack_into('<H',raw,56,count+1)
 path.write_bytes(raw)
