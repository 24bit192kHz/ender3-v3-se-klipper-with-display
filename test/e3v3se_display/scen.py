import sys,io,contextlib,traceback;sys.path.insert(0,'.')
import crawl as C
def run(name, steps):
    out=io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            p,d,err=C._play([])
            for st in steps:
                if isinstance(st,str): p.reactor.t+=1; d.key_event(st,p.reactor.t); p.reactor.run(1.2)
                else: st(p,d); p.reactor.run(3)
        print('%-40s OK   screen=%s'%(name,C.NAMES.get(d.checkkey)), [g for g in p.gcode.sent][-3:])
    except Exception:
        print('%-40s FAIL'%name); print(traceback.format_exc().splitlines()[-4:])
def start_print(p,d):
    p.objs['print_stats'].st.update(state='printing',filename='benchy.gcode',print_duration=100); p.objs['virtual_sdcard'].st.update(is_active=True,progress=0.1)
def finish(p,d):
    p.objs['print_stats'].st.update(state='complete'); p.objs['virtual_sdcard'].st.update(is_active=False,progress=1.0)
def cancel(p,d): p.objs['print_stats'].st.update(state='cancelled'); p.objs['virtual_sdcard'].st.update(is_active=False)
def m117(p,d):
    class DS: message='Auto Z offset saved'
    d.display_status=DS()
def idle(p,d): p.reactor.run(400)
run('fluidd print while in Prepare submenu',['down','click','down',start_print])
run('fluidd print while in Misc',['down','down','down','click',start_print])
run('print then finish',[start_print,finish])
run('print then cancel from fluidd',[start_print,cancel])
run('pause/resume from screen',[start_print,'down','click','click','up','click'])
run('M117 popup then dismiss',[m117,'click'])
run('long click on main',['long_click','long_click'])
run('dim after 400s then wake',[idle,'down'])
run('extrude with cold nozzle',['down','click','down','click','down','down','down','down','click','down','down','click'])
run('home from prepare',['down','click','down','down','down','click'])
run('icon finder',[lambda p,d:d.cmd_IconFinder(None),'down','down','click'])
