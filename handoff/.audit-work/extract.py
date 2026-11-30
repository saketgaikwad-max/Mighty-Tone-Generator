import json,sys,os,re,glob
def ext(src,dst,label):
    out=[f"# SOURCE: {label}\n# FILE: {src}\n"]
    for i,line in enumerate(open(src),1):
        try:o=json.loads(line)
        except: continue
        if 'message' not in o:
            if o.get('status')=='error': out.append(f"[L{i} TURN_ENDED error: {o.get('error')}]\n")
            continue
        r=o['role'].upper(); c=o['message']['content']
        if isinstance(c,str): c=[{'type':'text','text':c}]
        for x in c:
            t=x.get('type')
            if t=='text':
                s=x['text']
                s=re.sub(r'<manually_attached_skills>.*?</manually_attached_skills>','<manually_attached_skills>[skill body omitted]</manually_attached_skills>',s,flags=re.S)
                out.append(f"[L{i} {r}]\n{s}\n")
            elif t=='tool_use':
                n=x['name']; inp=x.get('input',{})
                if not isinstance(inp,dict): inp={'raw':str(inp)}
                if n in ('AskQuestion','CreatePlan','Task','SwitchMode','TodoWrite') or (n=='CallDynamicTool' and inp.get('toolName') in ('Task','SwitchMode','TodoWrite')):
                    out.append(f"[L{i} {r} TOOL {n}]\n{json.dumps(inp,ensure_ascii=False)[:20000]}\n")
                elif n in ('Write','StrReplace'):
                    p=inp.get('path','')
                    body=inp.get('contents') or ('OLD: '+str(inp.get('old_string',''))[:1500]+'\nNEW: '+str(inp.get('new_string','')))
                    lim=6000 if p.endswith(('.md','.mdc')) else 300
                    out.append(f"[L{i} {r} TOOL {n} {p}]\n{body[:lim]}\n")
                elif n=='UpdateCurrentStep':
                    if inp.get('final_summary'): out.append(f"[L{i} {r} FINAL_SUMMARY]\n{inp['final_summary']}\n")
                else:
                    d=inp.get('description') or inp.get('command') or inp.get('path') or inp.get('pattern') or inp.get('toolName') or ''
                    out.append(f"[L{i} tool {n}: {str(d)[:160]}]\n")
    open(dst,'w').write('\n'.join(out))
    return sum(len(s) for s in out)
W='/Users/saket.gaikwad/Guitar/handoff/.audit-work'
T=os.path.expanduser('~/.cursor/projects/Users-saket-gaikwad-Guitar/agent-transcripts')
m={}
for d in sorted(glob.glob(os.path.expanduser('~/Guitar-handoff/chats/*/'))):
    n=os.path.basename(d.rstrip('/'))
    print(n, ext(d+'raw.jsonl',f'{W}/chat-{n}.txt',n))
# mapping
mp=dict(l.split(' -> ') for l in open(f'{W}/map.txt').read().strip().splitlines())
for n,u in mp.items():
    sd=f'{T}/{u}/subagents'
    if os.path.isdir(sd):
        os.makedirs(f'{W}/sub-{n[:2]}',exist_ok=True)
        tot=0
        for s in sorted(glob.glob(sd+'/*.jsonl')):
            tot+=ext(s,f'{W}/sub-{n[:2]}/'+os.path.basename(s)[:-6]+'.txt',f'subagent of {n}: {os.path.basename(s)}')
        print('sub',n,tot)
# supplementary
for u in ['b2ef8d11-49ad-4eec-b8ec-0dcc8cca1fcd','10858e37-bce1-404a-81b5-28525d4ba21c','14394a36-17ea-422b-91f5-17b93d0cb8f3','4e0204bf-78af-45b7-8e57-f990ccc8aac1','82c03f9f-e593-4e01-9e39-8e7eda159c68','a55f1f51-ee75-4775-8a65-6441aa85cbe8','c0f89eaa-b388-4e8c-85d3-a3029b504fd6','3e55b431-a6fb-41f9-9caf-ff8b77389b23']:
    print('supp',u,ext(f'{T}/{u}/{u}.jsonl',f'{W}/supp-{u[:8]}.txt',f'live transcript {u}'))
    sd=f'{T}/{u}/subagents'
    if os.path.isdir(sd):
        os.makedirs(f'{W}/supp-{u[:8]}-sub',exist_ok=True); tot=0
        for s in sorted(glob.glob(sd+'/*.jsonl')):
            tot+=ext(s,f'{W}/supp-{u[:8]}-sub/'+os.path.basename(s)[:-6]+'.txt',f'subagent of {u}: {os.path.basename(s)}')
        print('  sub',tot)
