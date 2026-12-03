# Remaining time: slicer estimate counted from the first layer (warm-up shows the full estimate),
# file progress when the file has no estimate or the print overruns.
import os, tempfile, fake
p, d = fake.make()
tmp = tempfile.mkdtemp(); fn = 'remain.gcode'; path = os.path.join(tmp, fn)
with open(path, 'w') as f:
    f.write('; start\n' + 'START_HOME_HEAT BED=55\n' * 400)
    for i in range(50):
        f.write(';LAYER_CHANGE\n;Z:%.1f\n' % (0.2 * (i + 1)) + 'G1 X10 Y10 E0.1\n' * 40)
p.objs['virtual_sdcard'].sdcard_dirname = tmp; d.rd_job.gcode_dir_fn = lambda: tmp
sd, ps = p.objs['virtual_sdcard'].st, p.objs['print_stats'].st
d.rd_job.get(fn); d.rd_layers.layers(path); p.reactor.run(3)
first = d.rd_layers.layers(path)[0][1]; size = os.path.getsize(path); est = 3600
d.pd.file_name = fn
def at(pos, dur):
    sd.update(is_active=True, file_path=path, file_position=pos, file_size=size, progress=pos / size)
    ps.update(state='printing', filename=fn, print_duration=dur); d.pd.job_Info = ps
    return d.fl_remain()
ok = True
def chk(name, got, want, tol=1):
    global ok
    good = abs(got - want) <= tol; ok &= good
    print('%-34s got %7.0f want %7.0f %s' % (name, got, want, 'ok' if good else 'FAIL'))
chk('warm-up (before first layer)', at(first // 2, 300), est)
chk('first layer reached at 320 s', at(first + 10, 320), est)
chk('600 s after the first layer', at(first + (size - first) // 3, 920), est - 600)
chk('overrun -> file progress', at(size - 100, 320 + est + 50), (320 + est + 50) / ((size - 100) / size) - (320 + est + 50), 2)
d._fl_t0 = None
chk('display restarted mid-print', at(first + (size - first) // 2, 2100), est / 2, 2)
d._fl_t0 = None; fake.FAKE_META[fn] = {'estimated_time': None}; d.rd_job.cache.clear(); d.rd_job.get(fn); p.reactor.run(3)
chk('no estimate -> file progress', at(size // 2, 1000), 1000 / ((size // 2) / size) - 1000, 2)
print('ALL PASS' if ok else 'FAIL')
