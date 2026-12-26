"""ctypes adapter to upstream libminisketch: 64-bit, nonzero IDs, no truncation."""
import ctypes as c
from pathlib import Path
class Mini:
    def __init__(self,path):
        self.path=Path(path).resolve()
        self.lib=c.CDLL(str(self.path))
        ptr=c.c_void_p;size=c.c_size_t;u=c.c_uint64;uint=c.c_uint
        for name,args,restype in [
          ('create',[uint,uint,size],ptr),('destroy',[ptr],None),
          ('add_uint64',[ptr,u],None),('serialized_size',[ptr],size),
          ('serialize',[ptr,ptr],None),('deserialize',[ptr,ptr],None),
          ('decode',[ptr,size,c.POINTER(u)],c.c_ssize_t),
          ('implementation_supported',[uint,uint],c.c_int),
          ('implementation_max',[],uint)]:
            fn=getattr(self.lib,'minisketch_'+name);fn.argtypes=args;fn.restype=restype;setattr(self,name,fn)
        supported=[i for i in range(self.implementation_max()+1) if self.implementation_supported(64,i)]
        if not supported:raise RuntimeError('64-bit minisketch not supported')
        self.impl=max(supported)
    def sketch(self,keys,cap,remote=None):
        obj=self.create(64,self.impl,cap)
        if not obj:raise RuntimeError('native minisketch create failed')
        try:
            n=self.serialized_size(obj)
            if n!=8*cap:raise RuntimeError('unexpected serialized size')
            if remote is not None:
                if len(remote)!=n:raise RuntimeError('bad sketch length')
                self.deserialize(obj,c.create_string_buffer(remote))
            for k in keys:
                if not 0<k<2**64:raise RuntimeError('invalid element')
                self.add_uint64(obj,k)
            if remote is None:
                buf=c.create_string_buffer(n);self.serialize(obj,buf);return buf.raw
            res=(c.c_uint64*cap)();count=self.decode(obj,cap,res)
            if count<0:return None
            if count>cap:raise RuntimeError('native decode invalid count')
            return set(res[:count])
        finally:self.destroy(obj)
    def selftest(self):
        for a,b in [({1,2,2**64-1},{2,3}),({42},{42}),(set(range(1,100)),set(range(2,101)))]:
            if self.sketch(b,8,self.sketch(a,8))!=a^b:raise RuntimeError('native minisketch conformance failed')
