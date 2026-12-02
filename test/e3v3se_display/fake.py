import sys, os, re, logging, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
import extras.e3v3se_display as D
import extras.TJC3224 as T
FONT = '/usr/share/fonts/TTF/DejaVuSansMono.ttf'
def rgb(c):
    r=(c>>11)&31; g=(c>>5)&63; b=c&31
    return (r*255//31, g*255//63, b*255//31)
SIZES={0:(8,8),1:(6,12),2:(8,16),3:(12,24),4:(16,32),5:(20,40),6:(24,48),7:(28,56),8:(32,64)}
ICONNAMES={}
for k,v in vars(D.E3v3seDisplay).items():
    if k.startswith('icon') and isinstance(v,int): ICONNAMES.setdefault(v,[]).append(k)
class FakeLCD(T.TJC3224_LCD):
    def __init__(self, serial=None):
        self.img=Image.new('RGB',(240,320),(0,0,0)); self.d=ImageDraw.Draw(self.img); self.ops=[]; self.lang=None
    def send(self): pass
    def draw_pictures(self, items):
        import difftest as _DT
        for it in items:
            if it[0] == 'fill':
                _, x, y, w, h, col = it; self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb(col)); continue
            if it[0] == 'line':
                _, x0, y0, x1, y1, col = it; self.d.line([x0, y0, x1, y1], fill=rgb(col)); continue
            if it[0] == 'xstr':
                _, x, y, w, h, fnt, fg, bg, xc, t = it
                self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb(bg))
                f, cw, ch = self._f(fnt + 1) if False else (None, 8, 16)
                tx = x if xc == 0 else (x + w - cw * len(t) if xc == 2 else x + (w - cw * len(t)) // 2)
                self.d.text((tx, y + (h - ch) // 2), t, fill=rgb(fg)); continue
            idx, x, y, w, h, crop = it
            self.ops.append(('pic', idx, x, y, w, h, crop))
            if not (0 <= x and 0 <= y and x + w <= 240 and y + h <= 320): self.ops.append(('OOB-pic', idx, x, y, w, h))
            im = _DT.picture(idx)
            self.img.paste(im if crop is None else im.crop((crop[0], crop[1], crop[0] + w, crop[1] + h)), (x, y))
        self.d = ImageDraw.Draw(self.img)
    def _f(self,size): w,h=SIZES.get(size,(8,16)); return ImageFont.truetype(FONT,h-2),w,h
    def clear_screen(self,color=0): self.d.rectangle([0,0,239,319],fill=rgb(color)); self.ops.append(('clear',))
    def set_backlight_brightness(self,b): self.ops.append(('bl',b))
    def draw_point(self,color,x,y): self.d.point((x,y),fill=rgb(color))
    def draw_line(self,color,x0,y0,x1,y1): self.d.line([x0,y0,x1,y1],fill=rgb(color))
    def draw_rectangle(self,mode,color,x0,y0,x1,y1):
        self.ops.append(('rect',mode,x0,y0,x1,y1))
        for v in (x0,x1):
            if not 0<=v<=240: self.ops.append(('OOB-rect',x0,y0,x1,y1))
        for v in (y0,y1):
            if not 0<=v<=320: self.ops.append(('OOB-rect',x0,y0,x1,y1))
        if mode: self.d.rectangle([min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1)],fill=rgb(color))
        else: self.d.rectangle([min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1)],outline=rgb(color))
    def draw_circle(self,c,x,y,r): self.d.ellipse([x-r,y-r,x+r,y+r],outline=rgb(c))
    def fill_circle(self,c,x,y,r): self.d.ellipse([x-r,y-r,x+r,y+r],fill=rgb(c))
    def draw_string(self,show_bg,size,fc,bc,x,y,s):
        s=str(s)[:40]; f,w,h=self._f(size)
        if show_bg: self.d.rectangle([x,y,x+w*len(s),y+h],fill=rgb(bc))
        self.d.text((x,y),s,font=f,fill=rgb(fc)); self.ops.append(('text',x,y,s))
        if x+w*len(s)>240 or y+h>320 or x<0 or y<0: self.ops.append(('OOB-text',x,y,s))
    def draw_int_value(self,show_bg,zf,zm,size,c,bc,iNum,x,y,value):
        s=str(int(value)).rjust(iNum,'0' if zf else ' ')
        if len(str(int(value)))>iNum: self.ops.append(('OVERFLOW-int',iNum,value,x,y))
        self.draw_string(show_bg,size,c,bc,x,y,s)
    def draw_float_value(self,show_bg,zf,zm,size,c,bc,iNum,fNum,x,y,value):
        v=value/(10**fNum); s=('%0*.*f'%(iNum+fNum+1,fNum,v)) if zf else ('%*.*f'%(iNum+fNum+1,fNum,v))
        if len(str(int(abs(v))))>iNum: self.ops.append(('OVERFLOW-float',iNum,fNum,value,x,y))
        self.draw_string(show_bg,size,c,bc,x,y,s)
    def draw_signed_float(self,show_bg,size,c,bc,iNum,fNum,x,y,value):
        v=value/(10**fNum); s='%+.*f'%(fNum,v); self.draw_string(show_bg,size,c,bc,x,y,s)
    def draw_icon(self,show_bg,lib,pic,x,y):
        names=ICONNAMES.get(pic,['?%d'%pic])
        if lib!=0:
            n=[k for k in names if 'TEXT' in k.upper() or k.startswith('icon_text')] or names
        else:
            n=[k for k in names if 'TEXT' not in k.upper()] or names
        label=n[0].replace('icon_TEXT_','').replace('icon_text_','T:').replace('icon_','')
        f=ImageFont.truetype(FONT,9)
        col=(255,200,60) if lib!=0 else (90,200,255)
        tw=int(self.d.textlength(label,font=f))+4
        self.d.rectangle([x,y,x+tw,y+11],outline=col); self.d.text((x+2,y),label,font=f,fill=col)
        self.ops.append(('icon',lib,pic,x,y,label))
    def draw_image(self,id=1): self.ops.append(('image',id)); self.d.rectangle([0,0,239,319],fill=(30,60,90))
    def move_screen_area(self,direction,offset,bc,x0,y0,x1,y1):
        if direction in (2,3) and x1>x0 and y1>y0:
            # shift content inside the region, vacated band filled with background
            if direction==2:
                reg=self.img.crop((x0,y0+offset,x1,y1)); self.d.rectangle([x0,y1-offset,x1,y1],fill=rgb(bc)); self.img.paste(reg,(x0,y0))
            else:
                reg=self.img.crop((x0,y0,x1,y1-offset)); self.d.rectangle([x0,y0,x1,y0+offset],fill=rgb(bc)); self.img.paste(reg,(x0,y0+offset))
            self.ops.append(('scroll',direction,offset)); return
        # legacy DWIN 'copy area from cached picture' call: (mode, xs, ys, xe, ye, dest_x, dest_y)
        xs,ys,xe,ye,dx,dy=offset,bc,x0,y0,x1,y1
        self.d.rectangle([dx,dy,dx+(xe-xs),dy+(ye-ys)],outline=(255,0,255))
        self.ops.append(('COPYAREA',xs,ys,xe,ye,dx,dy))
class Reactor:
    NEVER=9e99; NOW=0
    def __init__(s): s.timers=[]; s.t=1000.0
    def monotonic(s): return s.t
    def register_timer(s,cb,when=None): s.timers.append([cb,when if when is not None else s.NEVER]); return s.timers[-1]
    def update_timer(s,t,when): t[1]=when
    def mutex(s): return None
    def run(s,secs=1.0):
        end=s.t+secs
        while True:
            due=[t for t in s.timers if t[1]<=end]
            if not due: break
            t=min(due,key=lambda x:x[1]); s.t=max(s.t,t[1]); t[1]=t[0](s.t)
        s.t=end
class Obj:
    def __init__(s,st): s.st=st
    def get_status(s,et=None): return s.st
class SD(Obj):
    sdcard_dirname=os.path.join(os.path.dirname(os.path.abspath(__file__)),'gc')
    def get_file_list(s,check_subdirs=False): return [('benchy.gcode',1),('calib/cube 20mm.gcode',1),('calib/first layer test print long name.gcode',1),('vase.gcode',1)]
class GCode:
    def __init__(s,p): s.p=p; s.sent=[]; s.ready_gcode_handlers={}
    def register_command(s,*a,**k): pass
    def _process_commands(s,cmds,need_ack=False):
        for c in cmds: s.sent.append(c); s.p.apply(c)
    def run_script_from_command(s,c): s._process_commands([c])
    def run_script(s,c): s._process_commands([c])
    def respond_info(s,m): pass
def _fake_objects():
    objs=[]
    try:
        for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'gc','benchy.gcode')):
            if line.startswith('EXCLUDE_OBJECT_DEFINE'):
                nm=re.search(r'NAME=(\S+)',line).group(1).upper(); cx,cy=map(float,re.search(r'CENTER=([-\d.]+),([-\d.]+)',line).groups())
                poly=[[float(a),float(b)] for a,b in re.findall(r'\[([-\d.]+),([-\d.]+)\]',line)]
                objs.append({'name':nm,'center':[cx,cy],'polygon':poly})
            elif line.startswith(';LAYER_CHANGE'): break
    except OSError: pass
    return {'objects':objs,'excluded_objects':[],'current_object':objs[0]['name'] if objs else None}
class Printer:
    def __init__(s):
        s.reactor=Reactor(); s.gcode=GCode(s)
        s.objs={'gcode':s.gcode,
          'gcode_move':Obj({'homing_origin':[0,0,0,0],'extrude_factor':1.0,'absolute_coordinates':True,'absolute_extrude':True,'speed':25,'speed_factor':1.0}),
          'heater_bed':Obj({'temperature':24.0,'target':0}),'extruder':Obj({'temperature':25.0,'target':0}),
          'fan':Obj({'speed':0.0}),'print_stats':Obj({'filename':'','state':'standby','print_duration':0}),
          'virtual_sdcard':SD({'is_active':False,'progress':0}),
          'toolhead':Obj({'position':[0,0,0,0],'homed_axes':'','axis_maximum':[220,220,250,0],'max_velocity':500,'max_accel':3000,'square_corner_velocity':5,'max_accel_to_decel':1500}),
          'configfile':Obj({'config':{'bltouch':{'z_offset':'2.5'},'stepper_x':{'rotation_distance':'40','microsteps':'16'},'printer':{'max_velocity':'500','max_accel':'3000'}},'settings':{'printer':{'max_velocity':500,'max_accel':3000,'max_z_velocity':10},'stepper_x':{'rotation_distance':40,'microsteps':16},'stepper_y':{'rotation_distance':40,'microsteps':16},'stepper_z':{'rotation_distance':8,'microsteps':16},'extruder':{'rotation_distance':7.5,'microsteps':16}}}),
          'display_status':None,'exclude_object':Obj(_fake_objects()),'temperature_sensor mcu_temp':Obj({'temperature':33.8}),'bed_mesh':Obj({'profile_name':'default','probed_matrix':[[-0.353,-0.295,-0.245,-0.189,-0.111,-0.078,-0.038],[-0.222,-0.187,-0.146,-0.103,-0.068,-0.035,-0.015],[-0.106,-0.078,-0.073,-0.053,-0.033,-0.018,-0.035],[0.033,0.028,0.018,0.005,0.018,-0.040,-0.063],[0.103,0.058,0.043,0.015,-0.023,-0.071,-0.129],[0.124,0.068,0.045,-0.033,-0.071,-0.146,-0.227],[0.063,-0.008,-0.096,-0.149,-0.199,-0.275,-0.340]]}),'firmware_retraction':Obj({'retract_length':0.8,'retract_speed':40,'unretract_extra_length':0,'unretract_speed':30}),'system_stats':Obj({'sysload':0.42,'cputime':1234.5,'memavail':812000}),'heater_fan hotend_fan':Obj({'speed':0.0}),'temperature_sensor raspberry_pi':Obj({'temperature':62.0}),'manual_probe':Obj({'is_active':False,'z_position':0,'z_position_lower':None,'z_position_upper':None})}
        s.handlers={}
    def get_reactor(s): return s.reactor
    def lookup_objects(s, module=None):
        if module == 'gcode_macro':
            return [('gcode_macro '+n, None) for n in FAKE_MACROS]
        return []
    def lookup_object(s,n,default=Exception):
        if n in s.objs: return s.objs[n]
        if default is Exception: raise Exception('no object '+n)
        return default
    def load_object(s,c,n): return s.lookup_object(n,None)
    def register_event_handler(s,ev,cb): s.handlers.setdefault(ev,[]).append(cb)
    def get_state_message(s): return 'ok'
    def apply(s,c):
        m=re.match(r'M140 S(\d+)',c)
        if m: s.objs['heater_bed'].st['target']=int(m.group(1))
        m=re.search(r'M104 (?:T\d+ )?S(\d+)',c)
        if m: s.objs['extruder'].st['target']=int(m.group(1))
        if c.startswith('G28'): s.objs['toolhead'].st['homed_axes']='xyz'
        m=re.match(r'M106 S(\d+)',c)
        if m: s.objs['fan'].st['speed']=int(m.group(1))/255
        if c.startswith('M107'): s.objs['fan'].st['speed']=0
        m=re.match(r'EXCLUDE_OBJECT NAME=(\S+)',c)
        if m and 'exclude_object' in s.objs: s.objs['exclude_object'].st['excluded_objects'].append(m.group(1).upper())
        m=re.match(r'M220 S(\d+)',c)
        if m: s.objs['gcode_move'].st['speed_factor']=int(m.group(1))/100
        m=re.search(r'SET_GCODE_OFFSET Z=([-\d.]+)',c)
        if m: s.objs['gcode_move'].st['homing_origin'][2]=float(m.group(1))
        if c.startswith('SDCARD_PRINT_FILE'):
            s.objs['print_stats'].st.update(state='printing',filename='benchy.gcode',print_duration=600); s.objs['virtual_sdcard'].st.update(is_active=True,progress=0.42)
        if c=='PAUSE': s.objs['print_stats'].st['state']='paused'
        if c=='RESUME': s.objs['print_stats'].st['state']='printing'
        if c=='CANCEL_PRINT': s.objs['print_stats'].st['state']='cancelled'; s.objs['virtual_sdcard'].st['is_active']=False
class Config:
    def __init__(s,p,name,opts): s.p=p; s.name=name; s.o=opts
    def get_printer(s): return s.p
    def get_name(s): return s.name
    def get(s,k,default=None): return s.o.get(k,default)
    def getboolean(s,k,default=None): v=s.o.get(k,default); return v in (True,'True','true','1') if isinstance(v,str) else v
    def getint(s,k,default=None,**kw): return int(s.o.get(k,default))
    def getfloat(s,k,default=None,**kw): return float(s.o.get(k,default))
    def getsection(s,n): return Config(s.p,n,{'position_max':'250','position_min':'0','position_endstop':'0'})
    def getchoice(s,k,ch,default=None):
        v=s.o.get(k,default); return ch[v] if v in ch else v
    def get_prefix_sections(s,p): return []
    def error(s,m): return Exception(m)
class FakeBridge:
    def __init__(s,config): pass
    def register_callback(s,cb): pass
    def send_text(s,t): pass
D.E3V3SEMenuKeys=lambda config,cb: None
D.E3V3SEPrinterSerialBridge=FakeBridge
D.TJC3224_LCD=FakeLCD
FAKE_MACROS='AUTO_Z_OFFSET BED_MESH_FULL CLEAN_NOZZLE CANCEL_PRINT PAUSE RESUME LOAD_FILAMENT UNLOAD_FILAMENT PID_EXTRUDER PID_BED TEST_SPEED BEEP OFF PRINT_START PRINT_END _MENU_GUARD _CLIENT_LINEAR_MOVE'.split()
GC_DIR=os.path.join(os.path.dirname(os.path.abspath(__file__)),'gc')
FAKE_META={
 'benchy.gcode':{'estimated_time':5301,'filament_total':4276.8,'filament_weight_total':12.58,'layer_height':0.2,'object_height':2.0,'slicer':'OrcaSlicer',
   'thumbnails':[{'width':96,'height':96,'relative_path':'.thumbs/8ptFidgetStar_PLA_3h15m-96x96.png'}]},
}
def fake_meta(fn):
    if fn in FAKE_META: return FAKE_META[fn]
    stem=fn.rsplit('/',1)[-1].rsplit('.',1)[0]
    return {'estimated_time':3600,'filament_total':2000.0,'layer_height':0.2,'object_height':10.0,'slicer':'OrcaSlicer',
            'thumbnails':[{'width':96,'height':96,'relative_path':'.thumbs/%s-96x96.png'%stem}]}
class SaveVars:
    def __init__(s, v): s.allVariables = v
def make(lang='english'):
    import os as _os
    custom = _os.environ.get('E3_CUSTOM')            # en | ar | prompt : custom tjc.tft mode
    opts = {'language':lang,'logging':False}
    p=Printer()
    if custom:
        opts['custom_tft'] = True
        if _os.environ.get('E3_TFTLANG'):           # second language of the screen file (default arabic)
            opts['custom_tft_language'] = _os.environ['E3_TFTLANG']
        p.objs['save_variables'] = SaveVars({} if custom == 'prompt' else {'display_language': custom})
    cfg=Config(p,'e3v3se_display',opts)
    d=D.E3v3seDisplay(cfg); p.objs['e3v3se_display']=d
    if hasattr(d,'rd_job'):
        d.rd_job.fetch_metadata=fake_meta; d.rd_job.gcode_dir_fn=lambda: GC_DIR
        d.rd_job.fetch_last_job=lambda: {'filename':'yafic_v2_rounded_topjointmod_PLA_1h47m.gcode','status':'completed','print_duration':6501}
    for cb in p.handlers.get('klippy:ready',[]): cb()
    p.reactor.run(5)
    return p,d
