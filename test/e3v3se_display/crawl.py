import sys,os,importlib,traceback,json,collections
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fake
OUT=sys.argv[1] if len(sys.argv)>1 and __name__=='__main__' else '/tmp/e3v3se-harness/shots_tmp'; os.makedirs(OUT,exist_ok=True)
def fresh():
    import extras.printerInterface as PI, extras.e3v3se_display as D
    importlib.reload(PI); importlib.reload(D)
    fake.D=D; D.E3V3SEMenuKeys=lambda c,cb:None; D.E3V3SEPrinterSerialBridge=fake.FakeBridge; D.TJC3224_LCD=fake.FakeLCD
    return fake.make()
KEYS='MainMenu SelectFile Prepare Control Misc PrintProcess AxisMove TemperatureID Motion Info Tune PLAPreheat TPUPreheat MaxSpeed MaxSpeed_value MaxAcceleration MaxAcceleration_value MaxJerk MaxJerk_value Step Step_value FeatureNotAvailable Move_X Move_Y Move_Z Extruder ETemp Homeoffset BedTemp FanSpeed PrintSpeed Print_window Popup_Window ManualProbeProcess MessagePopup IconFinder print_preview ObjectsPage MacrosPage MorePage LanguagePage'.split()
NAMES={getattr(fake.D.E3v3seDisplay,k):k for k in KEYS}
def sels(d):
    return tuple((k,v.now) for k,v in sorted(vars(type(d)).items()) if k.startswith('select_'))
def state(d): return (d.checkkey,sels(d))
import io,contextlib
def play(path):
  with contextlib.redirect_stdout(io.StringIO()):
    return _play(path)
def _play(path):
    p,d=fresh(); d.printer_ref=p; err=None
    for i,k in enumerate(path):
        p.reactor.t+=1
        try:
            d.key_event(k,p.reactor.t); p.reactor.run(1.2)
        except Exception as e:
            err=(i,traceback.format_exc()); break
    return p,d,err
ACTIONS=['down','up','click']
def main():
    global GC,seen,errors
    GC={}; seen={}; errors={}; q=collections.deque([[]]); MAXD=int(os.environ.get('MAXD','14')); n=0
    while q:
        path=q.popleft(); p,d,err=play(path); n+=1
        if err:
            key=err[1].strip().splitlines()[-1]
            errors.setdefault(key,(path,err[1])); continue
        st=state(d)
        if d.printer_ref.gcode.sent: GC.setdefault(' '.join(d.printer_ref.gcode.sent[-3:]),(NAMES.get(d.checkkey,d.checkkey),' '.join(path)))
        if st in seen: continue
        seen[st]=path
        name=NAMES.get(d.checkkey,str(d.checkkey))
        fn='%s/%03d_%s.png'%(OUT,len(seen),name); d.lcd.img.resize((480,640)).save(fn)
        bad=[o for o in d.lcd.ops if o[0].startswith(('OOB','OVER','COPYAREA'))]
        if bad: errors.setdefault('LAYOUT '+name+' '+str(bad[0]),(path,str(bad[:3])))
        if len(path)<MAXD:
            for a in ACTIONS: q.append(path+[a])
    print('plays',n,'states',len(seen))
    print('screens:',collections.Counter(NAMES.get(s[0],s[0]) for s in seen))
    for k,(path,tb) in errors.items():
        print('\n### ',k,'\n path:',' '.join(path)); print('\n'.join(tb.splitlines()[-6:]))
    print('\nGCODE emitted (last cmds -> screen, path):')
    for k,v in GC.items(): print(' ',repr(k),'->',v)
    json.dump({'seen':{str(k):v for k,v in seen.items()}},open(OUT+'/seen.json','w'))
if __name__=="__main__": main()
