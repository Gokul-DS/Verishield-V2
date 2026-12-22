"""Offline synthetic OCR regression exercise. Run python benchmark.py."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date
import json
from PIL import Image, ImageDraw, ImageFont
from services.neural_ocr import read_scan
from services.ocr_service import OcrError
from services.validation_service import parse_flexible_date

def run():
    cutoff = date(2026,12,22)
    rows = []
    with TemporaryDirectory() as root:
        for i, label in enumerate(['Expiry Date','Valid Until','Expiration Date','Expires on','Date of expiry','Valid through']):
            for variant,size,ink in [('standard',36,20),('small',18,40),('faint',30,217),('tiny',10,75),('blur',22,25),('washed',21,247)]:
                try:
                    font = ImageFont.truetype('DejaVuSans.ttf',size)
                except OSError:
                    font = ImageFont.truetype('arial.ttf',size)
                expired = (i + (variant=='small'))%2 == 0
                value = '2020-01-31' if expired else '2035-11-24'
                name = ['Jane Lee','Mira Rao','Alex Morgan'][i%3]
                lines = ['SYNTHETIC SAMPLE', 'Full Name: '+name, 'Date of Birth: 1995-06-14', label+': '+value]
                im = Image.new('RGB',(920,380),'white')
                ImageDraw.Draw(im).multiline_text((30,32),'\n'.join(lines),font=font,fill=(ink,)*3,spacing=20)
                path = Path(root)/'case.png'
                if variant == 'blur':
                    from PIL import ImageFilter
                    im=im.filter(ImageFilter.GaussianBlur(2.2))
                im.save(path)
                try:
                    fields = read_scan(path,'Passport')['extracted_fields']
                except OcrError as exc:
                    if 'No readable text' not in str(exc): raise
                    fields = {}
                got = parse_flexible_date(fields.get('expiry_date'))
                outcome = 'unread' if not got else ('TP' if expired else 'FP') if got.date()<cutoff else ('FN' if expired else 'TN')
                rows.append(dict(label=label,variant=variant,expected_expired=expired,outcome=outcome,
                    expiry_exact=fields.get('expiry_date')==value,dob_exact=fields.get('dob')=='1995-06-14',
                    name_exact=fields.get('full_name')==name,readings=fields))
    return dict(as_of=str(cutoff),cases=len(rows),**{k:sum(r[k] for r in rows) for k in ['expiry_exact','dob_exact','name_exact']},
                **{k:sum(r['outcome']==k for r in rows) for k in ['TP','FP','TN','FN','unread']},rows=rows)

if __name__ == '__main__':
    result=run()
    Path('benchmark-results.json').write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k!='rows'})
