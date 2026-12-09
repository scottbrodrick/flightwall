"""Trim a BDF font to code points 32-255. Usage: python tools/trim_bdf.py in.bdf out.bdf"""
import sys,re
src,dst=sys.argv[1],sys.argv[2]
txt=open(src,encoding='latin-1').read()
head,rest=txt.split('STARTCHAR',1)
chars=re.findall(r'STARTCHAR.*?ENDCHAR\n',('STARTCHAR'+rest),re.S)
keep=[c for c in chars if 32<=int(re.search(r'ENCODING (-?\d+)',c).group(1))<=255]
head=re.sub(r'CHARS \d+',f'CHARS {len(keep)}',head)
open(dst,'w',encoding='latin-1').write(head+''.join(keep)+'ENDFONT\n')
print(dst,len(keep))
