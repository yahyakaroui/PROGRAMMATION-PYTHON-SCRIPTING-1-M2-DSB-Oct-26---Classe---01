"""Contrôle structurel et rendu page par page, sans modification de l'application."""
from pathlib import Path
import sys, json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tmp/pdfs/lib'))
import fitz
from PIL import Image,ImageOps,ImageDraw
from pypdf import PdfReader
path=ROOT/'docs/Rapport_Application_Alerte_Velib.pdf'
doc=fitz.open(path); reader=PdfReader(path)
out=ROOT/'tmp/pdfs/pages';out.mkdir(parents=True,exist_ok=True)
report={'pages':len(doc),'pages_a4':True,'links_sommaire':[], 'pages_detail':[]}
for i,page in enumerate(doc):
    pix=page.get_pixmap(matrix=fitz.Matrix(1.3,1.3));pix.save(str(out/f'page_{i+1:02}.png'))
    text=page.get_text()
    outside=[]
    for word in page.get_text('words'):
        if word[0]<35 or word[2]>page.rect.width-35 or word[1]<10 or word[3]>page.rect.height-10:outside.append(word[4])
    report['pages_detail'].append({'page':i+1,'words':len(text.split()),'outside':outside,'beginning':text[:140]})
    if abs(page.rect.width-595.276)>1 or abs(page.rect.height-841.89)>1:report['pages_a4']=False
    if i==1: report['links_sommaire']=[{'page_destination':x.get('page',-1)+1,'kind':x['kind']} for x in page.get_links()]
for start in range(0,len(doc),4):
    sheet=Image.new('RGB',(840,1220),'#dbe3e1');draw=ImageDraw.Draw(sheet)
    for j in range(4):
        n=start+j
        if n>=len(doc):break
        im=Image.open(out/f'page_{n+1:02}.png');im.thumbnail((400,565))
        x=15+(j%2)*420;y=25+(j//2)*610
        sheet.paste(im,(x,y));draw.text((x,y+570),f'Page {n+1}',fill='black')
    sheet.save(out/f'planche_{start//4+1}.png')
report['text_accents_ok']='Vélib' in ''.join(p.extract_text() for p in reader.pages)
(ROOT/'docs/verification_pdf.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True))
