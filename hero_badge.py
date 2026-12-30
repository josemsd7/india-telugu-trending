"""One-title artwork badge pilot; leave every other card unchanged."""
import hashlib
import io
import pathlib
import urllib.parse
import urllib.request
from PIL import Image, ImageDraw, ImageFont

PILOT_ID = 'tt44090225'  # Hail Mary; pilot only until reviewed and approved
PUBLIC_BASE = 'https://josemsd7.github.io/india-telugu-trending/'
LABEL = 'AVAILABLE IN TELUGU'
MAX_BYTES = 8_000_000


def allowed_background(url, id_):
    u = urllib.parse.urlsplit(url or '')
    return (u.scheme == 'https' and u.hostname in {'images.metahub.space','live.metahub.space'}
            and not u.username and not u.password and not u.query and not u.fragment
            and u.path in {f'/background/{size}/{id_}/img' for size in ('small','medium','large','original')})


def render_badge(data):
    with Image.open(io.BytesIO(data)) as source:
        w,h = source.size
        if not (640 <= w <= 6000 and 360 <= h <= 4000 and 1.4 <= w/h <= 2.4):
            raise ValueError('unsupported background dimensions')
        source.load()
        artwork = source.convert('RGBA')
    overlay = Image.new('RGBA', artwork.size, (0,0,0,0))
    draw = ImageDraw.Draw(overlay)
    font_size=max(18, round(h*0.031))
    try: font=ImageFont.truetype('DejaVuSans-Bold.ttf',font_size)
    except OSError: font=ImageFont.load_default(size=font_size)
    bounds=draw.textbbox((0,0),LABEL,font=font)
    tw,th=bounds[2]-bounds[0],bounds[3]-bounds[1]
    px,py=round(h*0.023),round(h*0.014)
    bw,bh=tw+2*px,th+2*py
    # Title area is normally on the left. Keep the pill inside the upper-right safe area.
    x=w-round(w*0.10)-bw; y=round(h*0.14)
    draw.rounded_rectangle((x,y,x+bw,y+bh),radius=round(h*0.009),fill=(12,12,12,215),outline=(255,255,255,235),width=max(2,round(h*0.0028)))
    draw.text((x+px-bounds[0],y+py-bounds[1]),LABEL,font=font,fill=(255,255,255,255))
    result=Image.alpha_composite(artwork,overlay).convert('RGB')
    buf=io.BytesIO();result.save(buf,format='JPEG',quality=95,optimize=True,progressive=True)
    return buf.getvalue()


def decorate_pilot(card, evidence, out, fetcher=None):
    # Do not alter names, logos, posters, synopses, genres, original titles or any other cards.
    if card.get('id')!=PILOT_ID or card.get('type')!='movie' or evidence.get('source')!='dub':
        return card, None
    url=card.get('background')
    if not allowed_background(url,PILOT_ID):
        return card, {'id':PILOT_ID,'status':'skipped','reason':'unrecognized original artwork'}
    try:
        if fetcher:
            data=fetcher(url)
        else:
            request=urllib.request.Request(url,headers={'Accept':'image/jpeg,image/png','User-Agent':'TeluguTrendingCatalog/1.0 (catalog-only artwork)'})
            with urllib.request.urlopen(request,timeout=20) as response:
                if not allowed_background(response.geturl(),PILOT_ID):
                    raise ValueError('unrecognized artwork redirect')
                data=response.read(MAX_BYTES+1)
        if not data or len(data)>MAX_BYTES:
            raise ValueError('empty or oversized artwork')
        rendered=render_badge(data)
        name=f'hero-badges/{PILOT_ID}-{hashlib.sha256(rendered).hexdigest()[:16]}.jpg'
        path=pathlib.Path(out)/name
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(rendered)
        return dict(card, background=PUBLIC_BASE+name), {'id':PILOT_ID,'status':'rendered','url':PUBLIC_BASE+name,'source':url}
    except Exception as exc:
        # A failed cosmetic preview must never break catalog publishing.
        return card, {'id':PILOT_ID,'status':'skipped','reason':str(exc)[:160]}
