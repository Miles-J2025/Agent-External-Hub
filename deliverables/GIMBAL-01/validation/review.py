"""Read-only native results console for a regenerated STEP or PrusaSlicer toolpath.
On Windows --capture saves this program's own full window at its physical pixel size.
"""
import argparse
import csv
import ctypes
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import ttk

ROOT=Path(__file__).resolve().parents[1]
INK='#173249'
MUTE='#537080'
LINE='#d6e1e7'
TEAL='#007f7b'
GOLD='#cc7629'
WHITE='#ffffff'
BG='#f1f5f7'
FONT='Microsoft YaHei UI'


def capture(app,output):
    from ctypes import wintypes as W
    from PIL import Image
    U,G=ctypes.windll.user32,ctypes.windll.gdi32
    for fn in (U.GetParent,U.GetWindowDC,G.CreateCompatibleDC,G.CreateCompatibleBitmap,G.SelectObject):
        fn.restype=ctypes.c_void_p
    app.update_idletasks()
    handle=W.HWND(U.GetParent(W.HWND(app.winfo_id())))
    if not handle.value: handle=W.HWND(app.winfo_id())
    rect=W.RECT()
    assert U.GetWindowRect(handle,ctypes.byref(rect))
    w,h=rect.right-rect.left,rect.bottom-rect.top
    assert w>=app.winfo_width() and h>app.winfo_height()
    dc=W.HDC(U.GetWindowDC(handle))
    mem=W.HDC(G.CreateCompatibleDC(dc))
    bitmap=W.HBITMAP(G.CreateCompatibleBitmap(dc,w,h))
    old=W.HGDIOBJ(G.SelectObject(mem,bitmap))
    try:
        assert U.PrintWindow(handle,mem,2)
        G.SelectObject(mem,old)
        info=ctypes.create_string_buffer(40)
        import struct
        struct.pack_into('<IiiHHI',info,0,40,w,-h,1,32,0)
        buf=ctypes.create_string_buffer(4*w*h)
        assert G.GetDIBits(mem,bitmap,0,h,buf,info,0)==h
        img=Image.frombytes('RGB',(w,h),buf.raw,'raw','BGRX')
        assert all(b-a>100 for a,b in img.getextrema())
        img.save(output,format='PNG')
        with Image.open(output) as check:
            assert check.size==(w,h) and check.format=='PNG'
            assert check.tobytes()==img.tobytes()
        print(json.dumps(dict(file=output.name,format='PNG',width=w,height=h,
                  window_px=[w,h],dpi=U.GetDpiForWindow(handle),method='PrintWindow own HWND',
                  pixel_roundtrip='identical')))
    finally:
        G.DeleteObject(bitmap)
        G.DeleteDC(mem)
        U.ReleaseDC(handle,dc)


def gcode(file):
    layers=[]
    z=0.
    kind=''
    x=y=e=0.
    vals=re.compile(r'([XYE])(-?[0-9.]+)')
    with file.open(encoding='utf8',errors='replace') as f:
        for line in f:
            if line.startswith(';Z:'):
                z=float(line[3:])
                layers.append([z,[]])
            elif line.startswith(';TYPE:'): kind=line[6:].strip()
            elif line.startswith(('G0 ','G1 ','G92 ')):
                d=dict(vals.findall(line.split(';')[0]))
                a,b,c=float(d.get('X',x)),float(d.get('Y',y)),float(d.get('E',e))
                if layers and c>e and (x!=a or y!=b) and not line.startswith('G92'):
                    layers[-1][1].append((x,y,a,b,kind))
                x,y,e=a,b,c
    return layers


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dir',default=ROOT/'build',type=Path)
    cli.add_argument('--part',help='STL stem, e.g. P01_bridge. Omit to review STEP.')
    cli.add_argument('--capture',type=Path)
    args=cli.parse_args()
    if sys.platform=='win32':
        try:ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        except AttributeError:ctypes.windll.user32.SetProcessDPIAware()
    elif args.capture:
        raise RuntimeError('Native PNG capture requires Windows')
    read=lambda name:json.loads((args.dir/name).read_text(encoding='utf8'))
    if args.part:
        file=args.dir/(args.part+'.gcode')
        layers=gcode(file)
        with (args.dir/'slice.csv').open(encoding='utf8') as f:
            row=next(i for i in csv.DictReader(f) if i['part']==args.part)
        assert len(layers)==int(row['layer_changes'])
        with (args.dir/'parts.csv').open(encoding='utf8') as f:
            part=next(i for i in csv.DictReader(f) if i['part']==args.part)
        meshes=read('mesh.json')
        solid=next(i for i in meshes if i['name']==args.part)
    else:
        step=read('step.json')
        file=args.dir/step['filename']
        assert hashlib.sha256(file.read_bytes()).hexdigest()==step['sha256']
        native=read('neutral.json')
        sweep=read('sweep.json')
        traces=read('wires.json')
        data=read('scene.json')
        limits=data['parameters']['mechanism']
    root=tk.Tk()
    root.title(file.name+'  |  GIMBAL-01   '+('PrusaSlicer 路径复核' if args.part else '实体与行程校核'))
    root.resizable(False,False)
    root.configure(bg=BG)
    root.geometry('1090x677+30+25')
    cv=tk.Canvas(root,width=1090,height=614,highlightthickness=0,bg=BG)
    cv.pack()
    def rect(x,y,w,h,c):
        cv.create_rectangle(x,y,x+w,y+h,outline='',fill=c)
    def txt(x,y,s,sz=16,c=INK,bold=False,anchor='w'):
        cv.create_text(x,y,text=s,fill=c,anchor=anchor,font=(FONT,-sz,'bold' if bold else 'normal'))
    def line(x,y,u,v,c=LINE,w=1):
        cv.create_line(x,y,u,v,fill=c,width=w)
    def metric(y,k,v):
        txt(756,y,k,15,MUTE)
        txt(1037,y,v,16,INK,True,'e')
        line(756,y+23,1037,y+23)
    def paint(value):
        cv.delete('all')
        rect(0,0,1090,79,INK)
        txt(28,27,'GIMBAL-01    /    '+('分层挤出路径' if args.part else '三轴运动校核'),20,WHITE,True)
        txt(28,56,file.name,16,'#c5dbe3')
        txt(1053,40,'实物打印与上电未验证',16,'#f0cea2',False,'e')
        rect(20,98,680,495,WHITE)
        rect(720,98,350,495,WHITE)
        if args.part:
            level,segments=layers[int(float(value))]
            txt(45,130,part['description']+'    /    Z = %.2f mm'%level,20,INK,True)
            txt(673,131,'第 %d / %d 层'%(int(float(value))+1,len(layers)),15,MUTE,False,'e')
            # Reconstruct XY toolpaths in their original plate coordinates.
            scale=1.77
            proj=lambda a,b:(365+(a-110)*scale,354-(b-110)*scale)
            for k in range(0,221,20):
                line(*proj(k,0),*proj(k,220),'#e8eef1')
                line(*proj(0,k),*proj(220,k),'#e8eef1')
            for x,y,u,v,kind in segments:
                color=GOLD if 'Support' in kind else TEAL if 'perimeter' in kind.lower() else '#536f89'
                line(*proj(x,y),*proj(u,v),color,1)
            txt(45,565,'外壁与轮廓',14,TEAL,True)
            txt(169,565,'实体与填充',14,'#536f89',True)
            txt(291,565,'支撑',14,GOLD,True)
            txt(666,565,'220 × 220 mm',14,MUTE,False,'e')
            txt(756,133,'切片回读',20,INK,True)
            txt(756,169,row['slicer'].replace('generated by ',''),15,MUTE)
            metric(220,'喷嘴 / 层高','0.4 / 0.2 mm')
            metric(272,'挤出移动',str(row['extrude_moves']))
            metric(324,'总用料估计',row['filament_g']+' g')
            metric(376,'零件净料估计',row['model_g']+' g')
            metric(428,'热床边缘余量',row['bed_margin_mm']+' mm')
            metric(480,'封闭实体数',str(solid['bodies']))
            metric(532,'网格体积误差',str(solid['volume_error_pct'])+'%')
        else:
            k=int(float(value))
            record=sweep[k]
            txt(46,132,'机械行程与控制范围',21,INK,True)
            txt(668,132,'单位  °',14,MUTE,False,'e')
            for j,s in enumerate('RPY'):
                y=204+81*j
                hard,soft=limits['hard_deg'][s],limits['soft_deg'][s]
                txt(47,y,'横滚  R' if s=='R' else '俯仰  P' if s=='P' else '航向  Y',16,INK,True)
                line(405-2*hard,y,405+2*hard,y,'#f1bf7f',17)
                line(405-2*soft,y,405+2*soft,y,TEAL,17)
                txt(398-2*hard,y,str(-hard),15,INK,False,'e')
                txt(413+2*hard,y,'+'+str(hard),15)
                txt(405,y+23,'±'+str(soft),14,TEAL,True,'center')
            for y in (204,285,366): line(405,y-12,405,y+12,INK,1)
            txt(405,161,'0',13,MUTE,False,'center')
            txt(47,415,'软件限位',14,TEAL,True)
            txt(145,415,'至机械止挡的余量',14,GOLD,True)
            line(47,445,670,445)
            txt(47,472,'组间软限位内最小值    /    '+('含电机与轴承内部' if k==0 else '外部件子集'),16,INK,True)
            for j,g in enumerate(('HY','YP','PR','YR')):
                match=next(r for r in record['groups'] if r['groups']==g)
                txt(49+154*j,511,g,14,MUTE)
                txt(49+154*j,544,'%.3f mm'%match['soft_mm'],18,TEAL,True)
            txt(756,132,'文件校验',20,INK,True)
            txt(756,167,'SHA256    '+step['sha256'][:21]+'…',14,MUTE)
            metric(211,'STEP 有效实体',str(step['solids']) if step['valid'] else '无效')
            metric(262,'中位候选对',str(native['box_candidates']))
            metric(313,'实体重叠',str(len(native['overlaps_mm3'])))
            metric(364,'角度步长',str(record['step'])+'°')
            metric(415,'姿态组合',format(record['poses'],','))
            metric(466,'意外接触',str(sum(r['unexpected'] for r in record['groups'])))
            metric(517,'线束通道 / 步长',str(len(traces['lines']))+' / '+str(traces['step'])+'°')
            txt(756,566,'离散检查，限于当前参数与线束模型',14,MUTE)
    if args.part:
        ctrl=tk.Scale(root,from_=0,to=len(layers)-1,command=paint,orient='horizontal',
                      resolution=1,showvalue=False,length=1030,bg=BG,highlightthickness=0)
        ctrl.pack(pady=8)
        select=next((i for i,(z,ss) in enumerate(layers) if z>23 and len(ss)>850),len(layers)//2)
        ctrl.set(select)
        paint(select)
    else:
        bar=ttk.Frame(root)
        bar.pack(pady=10)
        ttk.Button(bar,text='全体刚性件',command=lambda:paint(0)).pack(side='left',padx=6)
        ttk.Button(bar,text='外部件子集',command=lambda:paint(1)).pack(side='left',padx=6)
        paint(1)
    if args.capture:
        root.update_idletasks()
        root.update()
        root.after(650,root.quit)
        root.mainloop()
        capture(root,args.capture)
        root.destroy()
    else:
        root.mainloop()


if __name__=='__main__':main()
