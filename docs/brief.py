"""Recreate the briefing from the documented test results and portal capture."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.graphics import renderPDF,renderSVG
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
import os
os.chdir(Path(__file__).parent)
for face in ['Regular','Bold']:
    pdfmetrics.registerFont(TTFont(face,'/usr/share/fonts/truetype/open-sans/OpenSans-'+face+'.ttf'))
ink='#16223C'
muted='#53617A'
blue='#5244DD'
green='#007F78'
pale='#F3F5FA'
violet='#EEEDFF'
teal='#E4F6F3'
line='#D6DCEA'
white='#FFFFFF'
C=HexColor
W,H=960,540
pdf=Canvas('Strata-brief.pdf',pagesize=(W,H))
pdf.setTitle('Strata | Linux memory pools and profiling')
def label(x,y,s,size=14,col=ink,bold=False):
    pdf.setFont('Bold' if bold else 'Regular',size)
    pdf.setFillColor(C(col))
    pdf.drawString(x,H-y,s)
def rect(x,y,w,h,col=pale,r=12):
    pdf.setFillColor(C(col))
    pdf.roundRect(x,H-y-h,w,h,r,stroke=0,fill=1)
def para(x,y,s,width,sz=14,col=muted,lead=21):
    row=''
    for w in s.split():
        if pdfmetrics.stringWidth((row+' '+w).strip(),'Regular',sz)>width:
            label(x,y,row,sz,col)
            y+=lead
            row=''
        row=(row+' '+w).strip()
    label(x,y,row,sz,col)
def header(n,title,section):
    label(44,38,'STRATA     /     '+section,11,blue,True)
    label(44,87,title,29,ink,True)
    rect(44,494,872,1,line,0)
    label(44,518,'Linux C11 and C++17     /     Release 1.0.0',11,muted)
    label(874,518,'0'+str(n)+' / 04',11,muted,True)
header(1,'Static memory for continuous signal processing','RELEASE 1.0.0')
para(44,124,'Size reusable buffers before deployment. Let C and C++ share one pool, then measure how the workload behaves under pressure.',820,18,muted,26)
for i,(v,k) in enumerate([('3.59 MiB','Static buffer capacity'),('1,088','Blocks across six classes'),('0','Observed heap calls in the test loop')]):
    x=44+i*295
    rect(x,185,282,111,violet if i!=2 else teal)
    label(x+18,235,v,30,blue if i!=2 else green,True)
    label(x+18,269,k,13,ink,True)
label(44,341,'For development',17,ink,True)
para(44,369,'Select CPU, heap and allocation tracing independently. Compare live processes, find peak class occupancy and review surviving allocations after the pipeline drains.',399)
label(515,341,'For deployment',17,ink,True)
para(515,369,'Generate the pool-only SDK. Check capacity before starting workers. Exhaustion returns NULL in C or throws std::bad_alloc through the PMR adapter.',395)
label(44,470,'The audit covered 10,000 successful C and PMR cycles per target using the example profile.',12,muted)
pdf.showPage()

d=Drawing(876,350)
def box(x,y,w,h,fill,stroke=None):
    d.add(Rect(x,350-y-h,w,h,rx=10,ry=10,fillColor=C(fill),strokeColor=C(stroke) if stroke else None))
def txt(x,y,s,sz=13,c=ink,b=False):
    d.add(String(x,350-y,s,fontName='Bold' if b else 'Regular',fontSize=sz,fillColor=C(c)))
def arrow(x,y,x2,y2,c=muted):
    d.add(Line(x,350-y,x2,350-y2,strokeColor=C(c),strokeWidth=1.7))
    dx,dy=(1 if x2>x else -1 if x2<x else 0),(1 if y2>y else -1 if y2<y else 0)
    d.add(Polygon([x2,350-y2,x2-7*dx+4*dy,350-y2+7*dy+4*dx,x2-7*dx-4*dy,350-y2+7*dy-4*dx],fillColor=C(c),strokeColor=None))
box(1,1,874,348,white)
box(2,3,262,344,pale,line)
txt(20,30,'OPERATOR WORKSTATION',12,blue,True)
box(19,48,228,82,white,line)
txt(33,72,'Pool designer',16,ink,True)
txt(33,95,'Classes, alignment, features')
txt(33,114,'Build for x86-64 or AArch64')
box(19,207,228,113,white,line)
txt(33,233,'Live monitor',16,ink,True)
txt(33,256,'Poll each process every second')
txt(33,277,'Direct IP or SSH jump host')
txt(33,298,'Trace export on demand')
box(386,3,488,344,pale,line)
txt(405,30,'LINUX BOARD   /   ONE INSTANCE PER PROCESS',12,blue,True)
box(404,48,211,82,white,line)
txt(418,72,'Application code',16,ink,True)
txt(418,95,'C allocation API')
txt(418,114,'C++17 PMR containers')
box(650,48,204,82,violet)
txt(664,72,'Static pool',16,blue,True)
txt(664,95,'Per-class free lists')
txt(664,114,'Optional ID and tag')
arrow(615,89,650,89,blue)
arrow(247,89,404,89,blue)
txt(282,76,'SDK + config',12,blue,True)
box(404,207,450,113,teal)
txt(419,233,'Optional profiling library',16,green,True)
txt(419,257,'Process and thread CPU     /     Heap calls and memory')
txt(419,279,'Class counters and outstanding allocations')
txt(419,300,'Read-only HTTP endpoint or JSON logs')
arrow(510,130,510,207,green)
arrow(753,130,753,207,green)
txt(520,175,'Linux /proc + hooks',12,green,True)
txt(763,175,'Pool API',12,green,True)
arrow(404,263,247,263,green)
txt(280,251,'Snapshots',12,green,True)
txt(281,284,'9411 to 9414',11,muted)
renderSVG.drawToFile(d,'architecture.svg')
header(2,'One pool per process, with an optional probe','SYSTEM ARCHITECTURE')
svg=Path('architecture.svg')
s=svg.read_text().replace('<title>...</title>','<title>Strata architecture</title>').replace('<desc>...</desc>','<desc>Static pool and optional process probe with a remote operator portal</desc>')
s=s.replace('font-family: Regular','font-family: Arial, sans-serif').replace('font-family: Bold','font-weight: bold; font-family: Arial, sans-serif')
svg.write_text(s)
renderPDF.draw(d,pdf,42,75)
pdf.showPage()
header(3,'Four live processes on one Linux host','DEMONSTRATION')
pdf.drawImage('monitor.png',44,58,473,383,preserveAspectRatio=True)
for y,h,s in [
    (139,'01    Find the busy worker','Select a process and inspect thread CPU. One fully occupied core reads as 100%.'),
    (240,'02    Check headroom','Compare used blocks, peak utilization and misses. Adjust the affected class in the next build.'),
    (346,'03    Reconcile allocations','Stop submissions and drain queues. Export active IDs, tags and timestamps to identify unexpected survivors.')]:
    label(550,y,h,15,blue,True)
    para(550,y+25,s,345,14)
label(550,468,'Native x86-64 capture with synthetic workloads.',12,muted)
pdf.showPage()
header(4,'Verification results','VERIFICATION')
rows=[
 ('C and C++ interfaces','C11 allocation and nested PMR strings passed on x86-64 and emulated AArch64.'),
 ('Capacity and ownership','Tests rejected a stale ID and a double return. A full class failed with larger blocks still available.'),
 ('Concurrent use','Six threads completed 120,000 allocation and return cycles per target.'),
 ('Heap audit','Six intercepted call counters stayed unchanged across 10,000 successful C and PMR cycles per target.'),
 ('Tracing cost','Tracing added 126,048 static bytes to the default pool object on both targets. The probe is separate.')]
for i,(a,b) in enumerate(rows):
    y=112+i*54
    rect(44,y,872,50,pale if i%2==0 else white,5)
    label(58,y+30,a,13,ink,True)
    para(300,y+21,b,590,13,muted,18)
rect(44,398,872,79,teal)
label(60,423,'Board acceptance remains open',15,green,True)
para(60,446,'Validate maximum latency, page faults, DMA ownership and capacity under overload on the intended board. Review unobserved allocation paths and confirm the target ABI and SSH route.',835,13,ink,18)
pdf.showPage()
if __name__=='__main__': pdf.save()
