"""Artificial fixture: pipeline verification ONLY, not paper evidence."""
from pathlib import Path
import argparse,random
from prepare_benchmark import write_jsonl
def make(out,n=32):
    out.mkdir(parents=True,exist_ok=False)
    qs=[];ss=[]
    names=['schedule_visit','route_parcel','reserve_room','register_asset']
    for i in range(n):
        tool=names[i%4];code=f'K{i:04d}X';loc=f'zone-{i%7}'
        turns=[]
        for j in range(12):
            if j==4:u=f'Remember my {tool} reference {code}.';a='Noted.'
            elif j==8:u=f'Use {loc} for that request.';a='Noted.'
            else:u=f'Unrelated request number {j}.';a='Acknowledged.'
            turns.extend([{'role':'user','content':u,'source_id':f'c{i}'},{'role':'assistant','content':a,'source_id':f'c{i}'}])
        ss.append({'session_id':f's{i}','original_conversation_ids':[f'c{i}'],'turns':turns})
        qs.append({'qa_id':f'qa_fixture_{i}','source_conversation_ids':[f'c{i}'],'query':f'Please {tool.replace("_"," ")} using my saved reference and location.',
                   'tool_call':{'name':tool,'arguments':{'reference':code,'location':loc}},'target_tool_schema':{'name':tool,'description':f'Artificial action {tool}','parameters':{'type':'object','properties':{'reference':{'type':'string'},'location':{'type':'string'}},'required':['reference','location']}},'complexity_metadata':{'level':'fixture'}})
    write_jsonl(out/'qa_dataset.jsonl',qs);write_jsonl(out/'Mem2ACT_conversation.jsonl',ss)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();make(a.out)
