#!/usr/bin/env python3
"""Task11 follow-up: classify stock module imported CRCs against Task08 exports
and stock vendor-module exports; compare common modules' metadata."""
from __future__ import annotations
import argparse, struct
from pathlib import Path

def elf_sections(data):
    if data[:4] != b'\x7fELF' or data[4] != 2 or data[5] != 1:
        raise ValueError('not ELF64 little endian')
    shoff=struct.unpack_from('<Q',data,0x28)[0]; shent=struct.unpack_from('<H',data,0x3a)[0]; shnum=struct.unpack_from('<H',data,0x3c)[0]; shstr=struct.unpack_from('<H',data,0x3e)[0]
    raw=[]
    for i in range(shnum):
        n,t,f,a,o,s,l,info,al,es=struct.unpack_from('<IIQQQQIIQQ',data,shoff+i*shent); raw.append((n,t,f,a,o,s,l,info,al,es))
    _,_,_,_,so,ss,_,_,_,_=raw[shstr]; names=data[so:so+ss]; out=[]
    for r in raw:
        n=r[0]; e=names.find(b'\0',n); out.append((names[n:e].decode('ascii','replace'),*r[1:]))
    return out

def sec_bytes(data, recs, name):
    for nm,t,f,a,o,s,l,info,al,es in recs:
        if nm==name: return data[o:o+s]
    return b''

def parse_versions(sec):
    out={}
    for i in range(0,len(sec)-63,64):
        rec=sec[i:i+64]; crc=struct.unpack_from('<Q',rec,0)[0]; name=rec[8:64].split(b'\0',1)[0].decode('ascii','replace')
        if name: out[name]=crc
    return out

def parse_modinfo(sec):
    out={}
    for rec in sec.split(b'\0'):
        if rec and b'=' in rec:
            k,v=rec.split(b'=',1); out.setdefault(k.decode('ascii','replace'),[]).append(v.decode('ascii','replace'))
    return out

def module_exports(data, recs):
    # exported symbols appear as __ksymtab_<symbol> local symbols in .symtab
    symsec=None
    for nm,t,f,a,o,s,l,info,al,es in recs:
        if nm=='.symtab': symsec=(o,s,l,es); break
    if not symsec: return set()
    o,s,l,es=symsec
    if not l or l>=len(recs): return set()
    strsec=recs[l]; stro,strs=strsec[4],strsec[5]; st=data[stro:stro+strs]
    res=set()
    for i in range(0,s,es):
        if i+24>len(data[o:o+s]): break
        nameoff=struct.unpack_from('<I',data,o+i)[0]
        if nameoff>=len(st): continue
        e=st.find(b'\0',nameoff); nm=st[nameoff:e].decode('ascii','replace')
        if nm.startswith('__ksymtab_'):
            res.add(nm[len('__ksymtab_'):])
    return res

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--stock-dir',required=True); ap.add_argument('--task08-dir',required=True); ap.add_argument('--module-symvers',required=True); ap.add_argument('--out',required=True)
    args=ap.parse_args(); stock={p.name:p for p in Path(args.stock_dir).glob('*.ko')}; task08={p.name:p for p in Path(args.task08_dir).glob('*.ko')}; common=sorted(stock.keys() & task08.keys())
    exports={}
    for line in open(args.module_symvers,encoding='utf-8'):
        f=line.rstrip('\n').split('\t')
        if len(f)>=3:
            try: exports[f[1]]=(int(f[0],0),f[2])
            except ValueError: pass
    stock_exports={}; stock_imports={}; parse_err=[]
    for n,p in sorted(stock.items()):
        try:
            d=p.read_bytes(); recs=elf_sections(d); stock_imports[n]=parse_versions(sec_bytes(d,recs,'__versions'))
            for s in module_exports(d,recs): stock_exports.setdefault(s,[]).append(n)
        except Exception as e: parse_err.append((n,str(e)))
    KL=[]; MOD=[]; UNK=[]; crmis=[]; matched=0
    for n in sorted(stock):
        for sym,crc in stock_imports.get(n,{}).items():
            if sym in exports:
                if exports[sym][0]==crc: matched+=1
                else: crmis.append((n,sym,crc,exports[sym][0]))
            elif sym in stock_exports: MOD.append((n,sym,crc))
            else: UNK.append((n,sym,crc))
    # compare __versions for common modules
    vdiff=[]
    for n in common:
        try:
            sd=stock[n].read_bytes(); td=task08[n].read_bytes(); sv=parse_versions(sec_bytes(sd,elf_sections(sd),'__versions')); tv=parse_versions(sec_bytes(td,elf_sections(td),'__versions'))
            if sv!=tv:
                only_s=sorted(set(sv)-set(tv)); only_t=sorted(set(tv)-set(sv)); cm=[(k,sv[k],tv[k]) for k in sorted(set(sv)&set(tv)) if sv[k]!=tv[k]]
                vdiff.append((n,len(sv),len(tv),only_s,only_t,cm))
        except Exception as e: parse_err.append((n,'versions '+str(e)))
    # modinfo differences excluding expected version metadata
    mi_diff=[]
    for n in common:
        try:
            sm=parse_modinfo(sec_bytes(stock[n].read_bytes(),elf_sections(stock[n].read_bytes()),'.modinfo'))
            tm=parse_modinfo(sec_bytes(task08[n].read_bytes(),elf_sections(task08[n].read_bytes()),'.modinfo'))
            for d in (sm,tm):
                for k in ('vermagic','scmversion','intree'): d.pop(k,None)
            if sm!=tm:
                keys=sorted(set(sm)|set(tm)); diffs={k:(sm.get(k),tm.get(k)) for k in keys if sm.get(k)!=tm.get(k)}
                mi_diff.append((n,diffs))
        except Exception as e: parse_err.append((n,'modinfo '+str(e)))
    lines=['# Task11 follow-up KMI/imported CRC classification','stock_modules=%d task08_modules=%d common=%d'%(len(stock),len(task08),len(common)),'task08_module_symvers_exports=%d'%len(exports),'stock_module_exported_symbols=%d from %d stock modules'%(len(stock_exports),sum(len(set(v)) for v in stock_exports.values())),'parse_errors=%d'%len(parse_err),'','imports_from_Task08_vmlinux_exports_matched=%d'%matched,'imports_from_Task08_vmlinux_exports_crc_mismatch=%d'%len(crmis),'imports_resolved_by_stock_vendor_module_exports=%d (distinct_symbols=%d)'%(len(MOD),len({x[1] for x in MOD})),'imports_NOT_found_in_Task08_symvers_nor_stock_vendor_exports=%d (distinct_symbols=%d)'%(len(UNK),len({x[1] for x in UNK})),'']
    for x in crmis[:80]: lines.append('CRC_MISMATCH '+str(x))
    for x in UNK[:120]: lines.append('UNRESOLVED '+str(x))
    lines += ['','## __versions differences among common basenames: %d'%len(vdiff)]
    for n,ls,lt,osy,tsy,cm in vdiff:
        lines.append(f'MODULE {n}: stock_imports={ls} task08_imports={lt} stock_only={len(osy)} task08_only={len(tsy)} crc_mismatch={len(cm)}')
        if osy: lines.append('  stock_only='+','.join(osy[:30]))
        if tsy: lines.append('  task08_only='+','.join(tsy[:30]))
        if cm: lines.append('  crc_mismatch='+str(cm[:10]))
    lines += ['','## .modinfo differences excluding vermagic/scmversion/intree: %d'%len(mi_diff)]
    for n,d in mi_diff[:120]: lines.append('MODINFO '+n+' '+str(d))
    if parse_err: lines += ['','## parse errors']+[str(x) for x in parse_err[:50]]
    out='\n'.join(lines)+'\n'; Path(args.out).write_text(out,encoding='utf-8',newline='\n'); print('\n'.join(lines[:30])); print('written',args.out)
if __name__=='__main__': main()
