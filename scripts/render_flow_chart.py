"""Generate CAP infographic using the official NSA annual summaries."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# NSA annual reports 2024 and 2025, figures excluding technical closures.
rows=[("WSA · 2025",73832,69289),("WSA · 2024",69419,70464),("NSA · 2025",24429,27693),("NSA · 2024",23985,26693)]
INK="#222b36"; RED="#d91e18"; MUTED="#626b76"; BG="#ffffff"
scale=2
im=Image.new("RGB",(880*scale,850*scale),BG)
d=ImageDraw.Draw(im)
def f(n,b=False):return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",n*scale)
def t(x,y,s,n=26,c=INK,b=False):d.text((x*scale,y*scale),s,font=f(n,b),fill=c,anchor="lt")
def rect(x,y,w,h,c):d.rectangle((x*scale,y*scale,(x+w)*scale,(y+h)*scale),fill=c)
def num(x):return f"{x:,}".replace(","," ")
rect(0,0,880,8,RED);t(32,32,"CTRL+ALT+POLSKA  /  RADAR ADMINISTRACJI",23,MUTED,True)
t(32,75,"Sprawy w sądach administracyjnych",36,INK,True)
t(32,125,"Porównanie roczne · 2025 i 2024",25,MUTED)
rect(32,178,28,28,INK);t(71,176,"Wpłynęło",26,INK,True)
rect(300,178,28,28,RED);t(339,176,"Załatwiono",26,INK,True)
x0=225; w=460
for i,(label,a,b) in enumerate(rows):
    y=241+i*121
    t(32,y+21,label,27,INK,True)
    for j,(value,col) in enumerate([(a,INK),(b,RED)]):
        yy=y+j*41
        ww=value/80000*w
        rect(x0,yy,w,29,"#eff1f3")
        rect(x0,yy,ww,29,col)
        t(x0+w+13,yy,num(value),27,INK,True)
    if i==1:rect(32,y+94,816,1,"#dfe3e8")
t(32,738,"Źródło: sprawozdania NSA za 2024 i 2025 r.",24,MUTED)
t(32,776,"Załatwione sprawy obejmują również wcześniejszy wpływ.",22,MUTED)
out=ROOT/"docs/charts/wplyw-zalatwione.png";out.parent.mkdir(exist_ok=True,parents=True);im.save(out,optimize=True)
