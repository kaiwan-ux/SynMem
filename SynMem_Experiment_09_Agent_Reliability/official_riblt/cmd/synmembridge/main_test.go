package main
import (
 "encoding/binary"
 "testing"
)
func keys(values ...uint64) []byte {
 out:=make([]byte,1+8*len(values));out[0]='e'
 for i,x:=range values{binary.BigEndian.PutUint64(out[1+i*8:],x)}
 return out
}
func TestTwoSets(t *testing.T){
 b:=bridge{}
 if _,err:=b.handle(keys(0,1,2,3,18446744073709551615));err!=nil{t.Fatal(err)}
 d:=keys(0,1,3,4,9223372036854775808);d[0]='d'
 if _,err:=b.handle(d);err!=nil{t.Fatal(err)}
 req:=[]byte{'p',0,0,0,32}
 for i:=0;i<32;i++{
  p,err:=b.handle(req);if err!=nil{t.Fatal(err)}
  if len(p)!=640{t.Fatalf("unexpected symbol bytes %d",len(p))}
  out,err:=b.handle(append([]byte{'a'},p...));if err!=nil{t.Fatal(err)}
  if len(out)==1&&out[0]==0{continue}
  if len(out)!=41||out[0]!=1||binary.BigEndian.Uint32(out[1:5])!=2||binary.BigEndian.Uint32(out[5:9])!=2{t.Fatalf("malformed difference %v",out)}
  missing,extra:=map[uint64]bool{},map[uint64]bool{}
  for j:=9;j<25;j+=8{missing[binary.BigEndian.Uint64(out[j:j+8])]=true}
  for j:=25;j<41;j+=8{extra[binary.BigEndian.Uint64(out[j:j+8])]=true}
  if !missing[2]||!missing[18446744073709551615]||!extra[4]||!extra[9223372036854775808]{t.Fatal("wrong difference")}
  return
 }
 t.Fatal("did not decode")
}
