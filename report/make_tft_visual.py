#!/usr/bin/env python3
"""Visual TFT explainer figure: scenes + timeline + attention + quantile output."""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, Polygon, FancyArrowPatch, Rectangle
from pathlib import Path
OUT=Path(__file__).resolve().parent/'figures'/'fig2_1_tft_architecture.png'
plt.rcParams['font.family']='DejaVu Sans'
fig,ax=plt.subplots(figsize=(16,10),dpi=200)
ax.set_xlim(0,160); ax.set_ylim(0,100); ax.axis('off')
fig.patch.set_facecolor('white'); ax.set_facecolor('white')

def box(x,y,w,h,fc,ec='#334155',r=2.2,lw=1.6):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle=f'round,pad=0,rounding_size={r}',fc=fc,ec=ec,lw=lw))
def txt(x,y,s,size=15,weight='bold',color='#0f172a',ha='center',va='center'):
    ax.text(x,y,s,fontsize=size,weight=weight,color=color,ha=ha,va=va,linespacing=1.25)
def arrow(x1,y1,x2,y2,color='#334155',lw=3):
    ax.annotate('',xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle='-|>',color=color,lw=lw,shrinkA=0,shrinkB=0))
def sun(cx,cy,r=3.2):
    for a in np.linspace(0,2*np.pi,12,endpoint=False):
        ax.plot([cx+(r+0.7)*np.cos(a),cx+(r+2)*np.cos(a)],[cy+(r+0.7)*np.sin(a),cy+(r+2)*np.sin(a)],color='#f59e0b',lw=2.6,solid_capstyle='round')
    ax.add_patch(Circle((cx,cy),r,fc='#fbbf24',ec='#d97706',lw=1.6))
def cloud(cx,cy,s=1.0,fc='#e2e8f0'):
    for dx,dy,r in [(-3,0,2.6),(0,1.2,3.4),(3.2,0,2.7),(0,-0.8,3.0)]:
        ax.add_patch(Circle((cx+dx*s,cy+dy*s),r*s,fc=fc,ec='none'))
    ax.add_patch(Rectangle((cx-4.6*s,cy-2.2*s),9.2*s,2.4*s,fc=fc,ec='none'))
def skyline(x,y,w,h,base='#64748b',win='#fde68a'):
    rng=np.random.default_rng(7); cx=x
    while cx<x+w-3:
        bw=rng.uniform(3.2,5.2); bh=rng.uniform(h*0.45,h)
        ax.add_patch(Rectangle((cx,y),bw,bh,fc=base,ec='none'))
        for wy in np.arange(y+1.2,y+bh-0.8,2.0):
            for wx in np.arange(cx+0.7,cx+bw-0.5,1.3):
                if rng.random()>0.45: ax.add_patch(Rectangle((wx,wy),0.65,0.85,fc=win,ec='none'))
        cx+=bw+0.55

txt(96,97.8,'TFT nhìn quá khứ, biết trước thời tiết, dự báo 3 ngày tới',18)
# ---- left top: past 7 days scene ----
box(2,58,48,34,'#dbeafe')
ax.add_patch(Rectangle((2,84),48,8,fc='#93c5fd',ec='none'))
sun(11,88,2.6); cloud(34,88.5,0.75,'#f1f5f9')
skyline(4,66,44,15,'#475569')
# smog dots
rng=np.random.default_rng(3)
ax.scatter(rng.uniform(4,48,90),rng.uniform(70,84,90),s=rng.uniform(4,26,90),c='#78716c',alpha=0.5,edgecolors='none')
t=np.linspace(0,1,80); y=61.5+2.2*np.sin(t*9)+1.4*np.sin(t*23+1)+t*1.5
ax.plot(5+t*42,y,color='#dc2626',lw=3)
ax.fill_between(5+t*42,59.5,y,color='#fca5a5',alpha=0.55)
txt(26,94.6,'7 NGÀY VỪA QUA',13.5)
txt(26,55.2,'168 giờ: bụi, ozone, gió, mưa, nhiệt độ…',13.5,weight='normal')
# ---- left bottom: city static ----
box(2,34,48,17,'#fef3c7')
skyline(5,37,30,10,'#92400e','#fef08a')
ax.add_patch(Circle((42,46),3.4,fc='#dc2626',ec='white',lw=2))
ax.add_patch(Polygon([[39.6,44.2],[44.4,44.2],[42,38.6]],fc='#dc2626',ec='none'))
ax.add_patch(Circle((42,46),1.35,fc='white',ec='none'))
txt(26,30.8,'THÀNH PHỐ NÀO?',15)
txt(26,27.2,'Hà Nội · TP.HCM · Đà Nẵng · Hải Phòng · Cần Thơ',12.5,weight='normal')
# ---- left bottom2: future weather ----
box(2,4,48,19,'#dcfce7')
sun(11,16,2.8); cloud(25,16.5,0.95,'#cbd5e1')
for dx in (-2.6,0,2.6): ax.plot([25+dx,24.2+dx],[12.6,9.4],color='#2563eb',lw=2.6,solid_capstyle='round')
for i,yy in enumerate((18,15.4,12.8)):
    xs=np.linspace(36,47,40); ax.plot(xs,yy+0.75*np.sin((xs-36)/11*np.pi*1.6+i),color='#0284c7',lw=2.8,solid_capstyle='round')
txt(26,21.2,'THỜI TIẾT 3 NGÀY TỚI ĐÃ BIẾT TRƯỚC',11.5)
txt(26,6.2,'nắng · mây · mưa · gió · lịch ngày giờ',12.5,weight='normal')
# arrows to center
arrow(51,75,62,63); arrow(51,42.5,62,52); arrow(51,13.5,62,41)
# ---- center TFT ----
box(63,30,34,44,'#ede9fe',ec='#6d28d9',lw=2.4)
txt(80,70,'TFT',26,color='#5b21b6')
txt(80,65.5,'chọn biến quan trọng\nnhớ diễn biến theo giờ',13,weight='normal')
# attention bars: hours, recent highlighted
heights=[0.18,0.25,0.2,0.34,0.3,0.55,0.42,0.38,0.62,0.5,0.78,0.95,1.0]
for i,h in enumerate(heights):
    c='#dc2626' if i>=10 else ('#f59e0b' if i>=7 else '#a78bfa')
    ax.add_patch(FancyBboxPatch((66.5+i*2.05,40),1.55,h*15,boxstyle='round,pad=0,rounding_size=0.45',fc=c,ec='none'))
ax.plot([66,94],[39.4,39.4],color='#6d28d9',lw=2)
txt(80,36.2,'chú ý mạnh vào giờ gần nhất',11.5,weight='normal')
txt(80,32.6,'(attention)',11.5,weight='normal',color='#6d28d9')
# ---- right output ----
arrow(98,52,109,52)
box(110,30,48,44,'#fee2e2',ec='#b91c1c',lw=2.2)
txt(134,70,'3 NGÀY TỚI · 72 GIỜ',16)
tt=np.linspace(0,1,100)
mid=52+7*np.sin(tt*7-0.6)+4*np.sin(tt*17)+tt*3
band=3.2+3.4*tt
ax.fill_between(114+tt*40,mid-band,mid+band,color='#fca5a5',alpha=0.75)
ax.plot(114+tt*40,mid,color='#b91c1c',lw=3.4)
ax.plot(114+tt*40,mid+band,color='#ef4444',lw=1.8,ls='--')
ax.plot(114+tt*40,mid-band,color='#ef4444',lw=1.8,ls='--')
for i,lab in enumerate(['24 giờ','48 giờ','72 giờ']):
    x=114+(i+1)/3*40-6.6
    ax.plot([114+(i+1)/3*40]*2,[42,64],color='#94a3b8',lw=1.4,ls=':')
    txt(x+6.6,39.6,lab,12,weight='normal')
txt(134,35.6,'đường giữa: dự báo chính\nvùng hồng: khoảng có thể dao động',12.5,weight='normal')
# pollutant chips
for i,(lab,c) in enumerate([('BỤI MỊN\nPM2.5','#dc2626'),('BỤI\nPM10','#ea580c'),('KHÍ OZONE\nO3','#0284c7')]):
    x=110+i*16.4
    box(x,14,15.2,12,'white',ec=c,lw=2.2)
    ax.add_patch(Circle((x+7.6,23.2),1.7,fc=c,ec='none'))
    txt(x+7.6,18.6,lab,12.5,color=c)
txt(134,9.5,'→ quy đổi thành VN_AQI để cảnh báo',14)
txt(134,5.2,'mốc 101: Kém · mốc 151: Xấu',12.5,weight='normal')
fig.savefig(OUT,bbox_inches='tight',facecolor='white')
print(OUT)
