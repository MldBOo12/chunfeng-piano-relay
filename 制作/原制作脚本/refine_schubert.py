from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
base=Path(__file__).parent
source=Path('/workspace/Daylight/制作/public')
frame=Image.open(base/'refs/prior-frame.png').convert('RGBA')
head=frame.crop((75,660,257,831))
poly=[(16,72),(23,62),(24,51),(33,43),(38,33),(57,32),(65,22),(74,19),(78,13),(89,8),(104,11),(112,12),(121,16),(130,23),(137,30),(138,42),(146,50),(147,64),(140,76),(139,91),(132,103),(127,115),(120,127),(113,134),(109,141),(89,142),(78,138),(60,130),(50,125),(43,117),(33,113),(29,102),(20,99),(16,89)]
mask=Image.new('L',head.size);ImageDraw.Draw(mask).polygon(poly,fill=255)
head.putalpha(mask.filter(ImageFilter.GaussianBlur(.65)))
def recolor(im):
 a=np.array(im)
 rgb=a[:,:,:3].astype('float32')
 v=rgb.max(axis=2)
 amount=np.clip((150-v)/52,0,1)[:,:,None]
 warmth=rgb*np.array([.79,.81,.70])
 a[:,:,:3]=np.clip(rgb*(1-amount)+warmth*amount,0,255).round().astype('uint8')
 return Image.fromarray(a)
body=recolor(Image.open(source/'cast-0-body.png').convert('RGBA'))
a=np.array(body)
old=Image.new('L',body.size)
points=[(0,0),(242,0),(240,170),(151,178),(127,178),(115,171),(106,167),(92,165),(84,163),(69,152),(62,146),(53,145),(0,163)]
ImageDraw.Draw(old).polygon(points,fill=255)
a[:,:,3]=np.maximum(0,a[:,:,3].astype('int16')-np.array(old)).astype('uint8')
body=Image.fromarray(a)
body.alpha_composite(head.resize((213,200),Image.Resampling.LANCZOS),(8,0))
for tag in ('1150561','1216019','974953'):
 p=base/tag/'制作/public'
 body.save(p/'cast-0-body.png')
 for arm in ('rear','front'):
  file=f'zang-hua-arms-v2/cast-0-{arm}.png'
  recolor(Image.open(source/file).convert('RGBA')).save(p/file)
prev=Image.new('RGBA',(242,398),(18,25,38))
prev.alpha_composite(body)
prev.convert('RGB').save(base/'refs/Schubert-body-review.jpg',quality=95)
