// SynMem adapter for the unmodified upstream riblt module. Not upstream code.
package main

import (
 "bufio"
 "encoding/binary"
 "fmt"
 "io"
 "os"
 "github.com/dchest/siphash"
 "github.com/yangl1996/riblt"
)
type item uint64
func (t item) XOR(u item) item { return t^u }
func (t item) Hash() uint64 { var b [8]byte; binary.LittleEndian.PutUint64(b[:],uint64(t));return siphash.Hash(123,456,b[:]) }
const maxFrame=32*1024*1024
const maxSymbols=8192
type bridge struct {
 enc riblt.Encoder[item]
 dec riblt.Decoder[item]
 encReady,decReady bool
 encN,decN int
}
func (b *bridge) handle(req []byte)(out []byte,err error){
 defer func(){if v:=recover();v!=nil {out=nil;err=fmt.Errorf("codec panic: %v",v)}}()
 if len(req)<1{return nil,fmt.Errorf("empty request")}
 data:=req[1:]
 switch req[0]{
 case 'e','d':
  if len(data)%8!=0{return nil,fmt.Errorf("bad key input")}
  if req[0]=='e'{b.enc.Reset();b.encN=0;b.encReady=true}else{b.dec.Reset();b.decN=0;b.decReady=true}
  for i:=0;i<len(data);i+=8{
   x:=item(binary.BigEndian.Uint64(data[i:i+8]))
   if req[0]=='e'{b.enc.AddSymbol(x)}else{b.dec.AddSymbol(x)}
  }
  return nil,nil
 case 'p':
  if len(data)!=4||!b.encReady{return nil,fmt.Errorf("bad encode request")}
  n:=int(binary.BigEndian.Uint32(data));if n<1||n>maxSymbols-b.encN{return nil,fmt.Errorf("prefix range")}
  result:=make([]byte,n*20)
  for i:=0;i<n;i++{
   c:=b.enc.ProduceNextCodedSymbol();if c.Count < -(1<<31) || c.Count > (1<<31)-1{return nil,fmt.Errorf("count overflow")}
   at:=i*20;binary.BigEndian.PutUint32(result[at:],uint32(int32(c.Count)));binary.BigEndian.PutUint64(result[at+4:],uint64(c.Symbol));binary.BigEndian.PutUint64(result[at+12:],c.Hash)
  }
  b.encN+=n;return result,nil
 case 'a':
  if !b.decReady||len(data)==0||len(data)%20!=0||len(data)/20>maxSymbols-b.decN{return nil,fmt.Errorf("bad decode input")}
  for i:=0;i<len(data);i+=20{
   c:=riblt.CodedSymbol[item]{HashedSymbol:riblt.HashedSymbol[item]{Symbol:item(binary.BigEndian.Uint64(data[i+4:i+12])),Hash:binary.BigEndian.Uint64(data[i+12:i+20])},Count:int64(int32(binary.BigEndian.Uint32(data[i:i+4])))}
   b.dec.AddCodedSymbol(c)
  }
  b.decN+=len(data)/20;b.dec.TryDecode()
  // Decoded is only a candidate, never the SynMem release decision.
  if !b.dec.Decoded(){return []byte{0},nil}
  remote,local:=b.dec.Remote(),b.dec.Local()
  if len(remote)+len(local)>maxSymbols*2{return nil,fmt.Errorf("unexpected decoder output size")}
  out=make([]byte,9+8*(len(remote)+len(local)));out[0]=1
  binary.BigEndian.PutUint32(out[1:5],uint32(len(remote)));binary.BigEndian.PutUint32(out[5:9],uint32(len(local)))
  i:=9
  for _,v:=range remote{binary.BigEndian.PutUint64(out[i:],uint64(v.Symbol));i+=8}
  for _,v:=range local{binary.BigEndian.PutUint64(out[i:],uint64(v.Symbol));i+=8}
  return out,nil
 default:return nil,fmt.Errorf("unknown request")
 }
}
func main(){
 r:=bufio.NewReader(os.Stdin);w:=bufio.NewWriter(os.Stdout);b:=bridge{};var h [4]byte
 for{
  _,err:=io.ReadFull(r,h[:]);if err==io.EOF{return};if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}
  n:=binary.BigEndian.Uint32(h[:]);if n==0||n>maxFrame{fmt.Fprintln(os.Stderr,"bad IPC length");os.Exit(1)}
  req:=make([]byte,n);if _,err=io.ReadFull(r,req);err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}
  p,e:=b.handle(req);status:=byte(0);if e!=nil{p=[]byte(e.Error());status=1}
  binary.BigEndian.PutUint32(h[:],uint32(len(p)+1))
  if _,err=w.Write(h[:]);err!=nil{os.Exit(1)};if err=w.WriteByte(status);err!=nil{os.Exit(1)}
  if _,err=w.Write(p);err!=nil{os.Exit(1)};if err=w.Flush();err!=nil{os.Exit(1)}
 }
}
