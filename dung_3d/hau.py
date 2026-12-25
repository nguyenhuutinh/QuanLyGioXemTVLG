"""Bỏ viền hộp của lớp hứng bóng: trừ nền mờ đều, làm nhạt dần ra mép."""
import os, sys, numpy as np
from PIL import Image
RA=os.path.join(os.path.dirname(os.path.abspath(__file__)),'ra','')
def sach(n):
    a=np.asarray(Image.open(RA+n+'.png').convert('RGBA')).astype('f4')/255
    al=a[...,3]; h,w=al.shape; nen=np.median(np.concatenate([al[0],al[-1],al[:,0],al[:,-1]]))
    nen+=.045; bong=np.clip((al-nen)/(1-nen),0,1)*.85; toi=a[...,:3].max(-1)<.02      # điểm chỉ có bóng thì màu đen
    yy,xx=np.mgrid[0:h,0:w]; m=np.minimum.reduce([yy,h-1-yy,xx,w-1-xx])/30.; bong*=np.clip(m,0,1)
    a[...,3]=np.where(toi,bong,al); return Image.fromarray((a*255).round().astype('u1'))
if __name__=='__main__':
    for n in sys.argv[1:]: sach(n).save(RA+'s_'+n+'.png')
