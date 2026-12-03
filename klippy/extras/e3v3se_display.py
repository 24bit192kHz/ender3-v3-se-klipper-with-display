import contextlib
import logging
import math
import time
import textwrap
import os
import re
from .display.menu_keys import MenuKeys
from .TJC3224 import TJC3224_LCD
from .printerInterface import PrinterData
from .serial_bridge import PrinterSerialBridge
from .rd_job import JobInfo
from .rd_layers import LayerPreview
from .fl_more import MorePagesMixin

def current_milli_time():
    return round(time.time() * 1000)


def _MAX(lhs, rhs):
    if lhs > rhs:
        return lhs
    else:
        return rhs


def _MIN(lhs, rhs):
    if lhs < rhs:
        return lhs
    else:
        return rhs


class select_t:
    now = 0
    last = 0

    def set(self, v):
        self.now = self.last = v

    def reset(self):
        self.set(0)

    def changed(self):
        c = self.now != self.last
        if c:
            self.last = self.now
            return c

    def dec(self):
        if self.now:
            self.now -= 1
        return self.changed()

    def inc(self, v):
        if self.now < (v - 1):
            self.now += 1
        else:
            self.now = v - 1
        return self.changed()

class E3V3SEMenuKeys(MenuKeys):
    """
    E3V3SEMenuKeys is a subclass of MenuKeys designed to
    customize initialization without modifying the original MenuKeys class.

    This class defaults the pins for the menu keys to the corresponding
    pins of the ender 3 v3 se 3d printer.
    """
    def __init__(self, config, callback):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.callback = callback
        buttons = self.printer.load_object(config, "buttons")
        # Register rotary encoder
        encoder_pins = config.get('encoder_pins', '^PA12, ^PA11')
        encoder_steps_per_detent = config.getchoice('encoder_steps_per_detent',
                                                    {2: 2, 4: 4}, 4)
        if encoder_pins is not None:
            try:
                pin1, pin2 = encoder_pins.split(',')
            except:
                raise config.error("Unable to parse encoder_pins")
            buttons.register_rotary_encoder(pin1.strip(), pin2.strip(),
                                            self.encoder_cw_callback,
                                            self.encoder_ccw_callback,
                                            encoder_steps_per_detent)
        self.encoder_fast_rate = config.getfloat('encoder_fast_rate',
                                                 .030, above=0.)
        self.last_encoder_cw_eventtime = 0
        self.last_encoder_ccw_eventtime = 0
        # Register click button
        self.is_short_click = False
        self.click_timer = self.reactor.register_timer(self.long_click_event)
        self.register_click_button(config, 'click_pin', self.click_callback, False,  '^!PB1')

    def register_click_button(self, config, name, callback, push_only=True, default_value=None,):
        pin = config.get(name, default_value)
        if pin is None:
            return
        buttons = self.printer.lookup_object("buttons")
        if config.get('analog_range_' + name, None) is None:
            if push_only:
                buttons.register_button_push(pin, callback)
            else:
                buttons.register_buttons([pin], callback)
            return
        amin, amax = config.getfloatlist('analog_range_' + name, count=2)
        pullup = config.getfloat('analog_pullup_resistor', 4700., above=0.)
        if push_only:
            buttons.register_adc_button_push(pin, amin, amax, pullup, callback)
        else:
            buttons.register_adc_button(pin, amin, amax, pullup, callback)


class E3V3SEPrinterSerialBridge(PrinterSerialBridge):
    """
    E3V3SEPrinterSerialBridge is a subclass of PrinterSerialBridge designed to
    customize initialization without modifying the original PrinterSerialBridge class.

    This class defaults the serial pins, baud, eol and serial bridge config to specific
    values used for the ender 3 v3 se 3d printer.
    """
    def __init__(self, config):
        self.callbacks = []
        self.printer = config.get_printer()
        self.name = config.get_name().split()[-1]
        self.eol = config.get('eol', default='')
        self._ready = False
        self.baud = getattr(config, "_e3_baud_override", None) or config.getint("baud", 115200)
        # how often the MCU forwards what the screen sent back (stock 0.2 s): replies to native
        # commands are what lets the driver send the next batch as soon as the panel is ready
        self.query_time = config.getfloat("bridge_query_time", 0.005, minval=0.005, maxval=1.0)
        self.serial_config = config.getint("config", 3)
        self._logging = config.getboolean("logging", False)

        self.reactor = self.printer.get_reactor()
        self.printer.register_event_handler("klippy:ready", self.handle_ready)
        self.printer.register_event_handler("klippy:disconnect",
            self.handle_disconnect)

        ppins = self.printer.lookup_object("pins")
        pin_params = ppins.lookup_pin(config.get("tx_pin", 'PA2'))
        rx_pin_params = ppins.lookup_pin(config.get("rx_pin" , 'PA3'))
        self.mcu = pin_params['chip']
        self.oid = self.mcu.create_oid()
        self.mcu.register_config_callback(self.build_config)

        self.input_buffer = ""

        self.serial_bridge = self.printer.load_object(config, "serial_bridge")
        self.serial_bridge.setup_bridge(self)

    def build_config(self):
        rest_ticks = self.mcu.seconds_to_clock(self.query_time)
        clock = self.mcu.get_query_slot(self.oid)
        self.mcu.add_config_cmd(
            "command_config_serial_bridge oid=%d clock=%d rest_ticks=%d config=%d baud=%d" % (
                self.oid, clock, rest_ticks, self.serial_config, self.baud))
        cmd_queue = self.mcu.alloc_command_queue()
        self.mcu.register_serial_response(self._handle_serial_bridge_response,
                                          "serial_bridge_response oid=%c text=%*s", self.oid)
        self.serial_bridge_send_cmd = self.mcu.lookup_command("serial_bridge_send oid=%c text=%*s", cq=cmd_queue)


class E3v3seDisplayMacro:
    def __init__(self, config):
        self.config = config
        printer = self.config.get_printer()
        parent = printer.lookup_object("e3v3se_display")
        id = config.get_name().split()[1]

        if not id.startswith("MACRO"):
            parent.error("Invalid section '%s'" % id)
            raise Exception("Invalid section '%s'" % id)

        gcode = config.get("gcode")
        label = config.get("label")
        icon = config.getint("icon", 14) # Defaults to icon_file

        parent.log("E3V3SE Display MACRO: id: '%s' label: '%s' icon: '%i' gcode: '%s'" % (id, label, icon, gcode))

        parent.custom_macros.append({
            "id": id,
            "icon": icon,
            "label": label,
            "gcode": gcode
        })


class NativeBatch:
    """Collects rectangles, text and pictures into ONE native dip (fill / xstr / pic). Mixed
    binary frames + a picture dip made the panel stall: the stock program draws binary text
    slowly and the dip has to wait for it (fence), ~0.9 s on a macros page entry."""
    def __init__(self, lcd):
        self._lcd = lcd
        self.items = []

    def __getattr__(self, k):
        return getattr(self._lcd, k)

    def draw_rectangle(self, mode, color, x0, y0, x1, y1):
        if mode:
            self.items.append(("fill", x0, y0, x1 - x0 + 1, y1 - y0 + 1, color))
        else:                                    # outline: four 1 px fills
            self.items += [("fill", x0, y0, x1 - x0 + 1, 1, color), ("fill", x0, y1, x1 - x0 + 1, 1, color),
                           ("fill", x0, y0, 1, y1 - y0 + 1, color), ("fill", x1, y0, 1, y1 - y0 + 1, color)]

    def draw_string(self, bg_on, font, color, bg, x, y, text):
        cw, ch = self._lcd.FONT_CELL.get(font, (8, 16))
        if not text:
            return
        # the panel renders ~0.8 ms per character, spaces included (13 padded macro rows took
        # 307 ms, unpadded 160 ms): keep the box (it paints its own background) and send only
        # the visible characters, aligned where the padding put them
        w = cw * len(text)
        core = text.strip(" ")
        if not core:
            self.items.append(("fill", x, y, w, ch, bg))
            return
        lead = len(text) - len(text.lstrip(" "))
        trail = len(text) - len(text.rstrip(" "))
        if lead:
            # never the panel's right-alignment (xcen=2 cut Arabic macro names on the panel,
            #): background fill + text at its exact position
            self.items.append(("fill", x, y, w, ch, bg))
            self.items.append(("xstr", x + cw * lead, y, cw * len(core), ch, font, color, bg, 0, core))
        else:
            self.items.append(("xstr", x, y, w, ch, font, color, bg, 0, core))      # left-aligned

    def draw_pictures(self, items):
        self.items.extend(items)

    def draw_line(self, color, x0, y0, x1, y1):
        self.items.append(("line", x0, y0, x1, y1, color))


class E3v3seDisplay(MorePagesMixin):

    ENCODER_DIFF_NO = 0  # no state
    ENCODER_DIFF_CW = 1  # clockwise rotation
    ENCODER_DIFF_FAST_CW = 2  # fast clockwise rotation
    ENCODER_DIFF_CCW = 3  # counterclockwise rotation
    ENCODER_DIFF_FAST_CCW = 4  # fast counterclockwise rotation
    ENCODER_DIFF_ENTER = 5  # click
    ENCODER_DIFF_LONG_ENTER = 6  # long click

    TROWS = 6
    MROWS = TROWS - 1  # Total rows, and other-than-Back
    HEADER_HEIGHT = 24  # Title bar height
    STATUS_Y = 260  # Y position of status area
    MLINE = 39  # Menu line height
    LBLX = 45  # Menu item label X
    MENU_CHR_W = 8
    STAT_CHR_W = 10

    MANUAL_PROBE_STEPS = [1.0, 0.1, 0.05]

    dwin_abort_flag = False  # Flag to reset feedrate, return to Home

    scroll_up = 2
    scroll_down = 3

    select_page = select_t()
    select_file = select_t()
    select_print = select_t()
    select_prepare = select_t()

    select_control = select_t()
    select_axis = select_t()
    select_temp = select_t()
    select_motion = select_t()
    select_tune = select_t()
    select_PLA = select_t()
    select_TPU = select_t()
    select_confirm = select_t()
    select_cancel = select_t()
    select_misc = select_t()
    select_icon_finder = select_t()
    select_print_preview = select_t()

    index_file = MROWS
    index_prepare = MROWS
    index_control = MROWS
    index_misc = MROWS
    index_tune = MROWS

    is_dimmed = False
    time_since_movement = 0
    display_dim_timeout = 300

    MainMenu = 0
    SelectFile = 1
    Prepare = 2
    Control = 3
    Misc = 4
    PrintProcess = 5
    AxisMove = 6
    TemperatureID = 7
    Motion = 8
    Info = 9
    Tune = 10
    PLAPreheat = 11
    TPUPreheat = 12
    MaxSpeed = 13
    MaxSpeed_value = 14
    MaxAcceleration = 15
    MaxAcceleration_value = 16
    MaxJerk = 17
    MaxJerk_value = 18
    Step = 19
    Step_value = 20
    FeatureNotAvailable = 21

    # Last Process ID
    Last_Prepare = 41   # was 21 = FeatureNotAvailable: a knob press while homing crashed
    last_status = ""

    # Back Process ID
    Back_Main = 22
    Back_Print = 23

    # Date variable ID
    Move_X = 24
    Move_Y = 25
    Move_Z = 26
    Extruder = 27
    ETemp = 28
    Homeoffset = 29
    BedTemp = 30
    FanSpeed = 31
    PrintSpeed = 32

    Print_window = 33
    Popup_Window = 34

    # New menus
    ManualProbeProcess = 35
    MessagePopup = 36
    IconFinder = 37

    print_preview = 38
    ObjectsPage = 39
    MacrosPage = 40

    MINUNITMULT = 10

    EncoderRateLimit = True

    dwin_zoffset = 0.0
    last_zoffset = 0.0

    # Picture ID
    Start_Process = 0

    # IMAGE LIBRARIES ID
    ICON = 0
    GIF_ICON = 27
    # custom screen files: language -> (code, page index offset); see scripts/e3v3se_tft/build.py
    TFT_LANGS = {"arabic": ("ar", 0), "chinese": ("zh", 0), "german": ("de", 0), "russian": ("ru", 600),
                 "french": ("fr", 600), "turkish": ("tr", 0), "spanish": ("es", 0), "italian": ("it", 0),
                 "portuguese": ("pt", 0), "japanese": ("ja", 0), "korean": ("ko", 0)}

    languages = {
        "chinese": 2,
        "english": 4,
        "german": 6,
        "russian": 9,
        "french": 12,
        "turkish": 15,
        "spanish": 17,
        "italian": 19,
        "portuguese": 21,
        "japanese": 23,
        "korean": 25
    }

    # ICON ID
    icon_logo = 0
    icon_print = 1
    icon_print_selected = 2
    icon_prepare = 3
    icon_prepare_selected = 4
    icon_control = 5
    icon_control_selected = 6
    icon_leveling = 7
    icon_leveling_selected = 8
    icon_hotend_temp = 9
    icon_bedtemp = 10
    icon_speed = 11
    icon_z_offset = 12
    icon_back = 13
    icon_file = 14
    icon_print_time = 15
    icon_remain_time = 16
    icon_tune = 17
    icon_tune_selected = 18
    icon_pause = 19
    icon_pause_selected = 20
    icon_continue = 21
    icon_continue_selected = 22
    icon_stop = 23
    icon_stop_selected = 24
    icon_bar = 25
    icon_more = 26

    icon_axis = 27
    icon_close_motor = 28
    icon_homing = 29
    icon_set_home = 30
    icon_preheat_pla = 31
    icon_preheat_tpu = 32
    icon_cool = 33
    icon_language = 34

    icon_move_x = 35
    icon_move_y = 36
    icon_move_z = 37
    icon_move_e = 38

    icon_temperature = 40
    icon_motion = 41
    icon_write_eeprom = 42
    icon_read_eeprom = 43
    icon_resume_eeprom = 44
    icon_info = 45

    icon_SetEndTemp = 46
    icon_SetBedTemp = 47
    icon_FanSpeed = 48
    icon_SetPLAPreheat = 49
    icon_SetTPUPreheat = 50

    icon_MaxSpeed = 51
    icon_MaxAccelerated = 52
    icon_MaxJerk = 53
    icon_Step = 54
    icon_PrintSize = 55
    icon_Version = 56
    icon_Contact = 57
    icon_StockConfiguraton = 58
    icon_MaxSpeedX = 59
    icon_MaxSpeedY = 60
    icon_MaxSpeedZ = 61
    icon_MaxSpeedE = 62
    icon_MaxAccX = 63
    icon_MaxAccY = 64
    icon_MaxAccZ = 65
    icon_MaxAccE = 66
    icon_MaxSpeedJerkX = 67
    icon_MaxSpeedJerkY = 68
    icon_MaxSpeedJerkZ = 69
    icon_MaxSpeedJerkE = 70
    icon_StepX = 71
    icon_StepY = 72
    icon_StepZ = 73
    icon_StepE = 74
    icon_Setspeed = 75
    icon_SetZOffset = 76
    icon_Rectangle = 77
    icon_BLTouch = 78
    icon_TempTooLow = 79
    icon_AutoLeveling = 80
    icon_TempTooHigh = 81
    icon_NoTips_C = 82
    icon_NoTips_E = 83
    icon_continue_button = 96
    icon_continue_button_hovered = 96
    icon_cancel_button = 72
    icon_confirm_button = 73
    icon_Info_0 = 90
    icon_Info_1 = 91
    icon_preview_placeholder = 143

    icon_progress_0 = 145
    icon_nozzle_heating_0 = 110
    icon_bed_heating_0 = 125

    # TEXT ICON ID
    icon_TEXT_header_main = 1
    icon_TEXT_header_printing = 20
    icon_TEXT_header_tune = 17
    icon_TEXT_header_file_selection = 26
    icon_TEXT_header_motion = 33
    icon_TEXT_header_move = 39
    icon_TEXT_header_prepare = 40
    icon_TEXT_header_pause = 27
    icon_TEXT_header_temperature = 49
    icon_TEXT_header_control = 80
    icon_TEXT_header_print_finish = 81
    icon_TEXT_header_leveling = 85
    icon_TEXT_header_max_speed = 88
    icon_TEXT_header_language_selection = 106
    icon_TEXT_header_info = 61
    icon_TEXT_header_PLA_settings = 62
    icon_TEXT_header_TPU_settings = 64

    icon_popup_nozzle_temp_too_high = 71
    icon_popup_nozzle_temp_too_low = 69
    icon_popup_bed_temp_too_low = 140
    icon_popup_bed_temp_too_high = 141
    icon_popup_unexpected_stoppage = 70
    icon_popup_filament_reloaded = 67
    icon_popup_filament_runout = 68
    icon_popup_pause_print = 76
    icon_popup_stop_print = 77
    icon_popup_homing = 84

    icon_TEXT_Print = 2
    icon_TEXT_Print_selected = 8
    icon_TEXT_Prepare = 3
    icon_TEXT_Prepare_selected = 9
    icon_TEXT_Control = 4
    icon_TEXT_Control_selected = 10
    icon_TEXT_Leveling = 14
    icon_TEXT_Leveling_selected = 15
    icon_TEXT_Info = 5
    icon_TEXT_Info_selected = 11
    icon_TEXT_Stop = 6
    icon_TEXT_Stop_selected = 12
    icon_TEXT_Pause = 7
    icon_TEXT_Pause_selected = 13
    icon_TEXT_Z_Offset = 16
    icon_TEXT_Tune = 78
    icon_TEXT_Tune_selected = 79
    icon_TEXT_Printing_Speed = 19
    icon_TEXT_continue = 96
    icon_TEXT_nozzle_temperature = 23
    icon_TEXT_fan_speed = 22
    icon_TEXT_back = 21
    icon_TEXT_bed_temperature = 24
    icon_TEXT_remain = 25
    icon_TEXT_store_configuration = 28
    icon_TEXT_read_configuration = 29
    icon_TEXT_reset_configuration = 30
    icon_TEXT_temperature = 31
    icon_TEXT_motion = 32
    # icon_TEXT_ =33
    icon_TEXT_preheat_tpu = 34
    icon_TEXT_preheat_pla = 35
    icon_TEXT_auto_home = 36
    icon_TEXT_Info = 37
    icon_TEXT_disable_stepper = 38
    icon_TEXT_cooldown = 41
    icon_TEXT_move_x = 42
    icon_TEXT_move_y = 43
    icon_TEXT_move_z = 44
    icon_TEXT_move_e = 45
    icon_TEXT_move_axis = 46
    icon_TEXT_preheat_pla_settings = 47
    icon_TEXT_preheat_tpu_settings = 48
    icon_TEXT_steps_per_mm = 54
    icon_TEXT_max_acceleration = 55
    icon_TEXT_max_corner = 56
    icon_TEXT_max_speed = 57
    icon_TEXT_save_pla_parameters = 63
    icon_TEXT_save_tpu_parameters = 65
    icon_TEXT_language_selection = 66
    icon_TEXT_pla_fan_speed = 100
    icon_TEXT_pla_nozzle_temperature = 101
    icon_TEXT_pla_bed_temperature = 102
    icon_TEXT_tpu_nozzle_temperature = 103
    icon_TEXT_tpu_bed_temperature = 104
    icon_TEXT_tpu_fan_speed = 105
    icon_TEXT_max_speed_x = 107
    icon_TEXT_max_speed_y = 108
    icon_TEXT_max_speed_z = 109
    icon_TEXT_max_speed_e = 110
    icon_TEXT_max_acceleration_x = 112
    icon_TEXT_max_acceleration_y = 113
    icon_TEXT_max_acceleration_z = 114
    icon_TEXT_max_acceleration_e = 115
    icon_TEXT_estimated_time = 127
    icon_TEXT_filament_used = 128
    icon_TEXT_layer_height = 129
    icon_TEXT_hardware_version = 156
    icon_TEXT_bed_size = 59
    icon_TEXT_contact = 60

    icon_text_printing_time = 18
    icon_text_remain_time = 25

    # Color Palette
    color_white = 0xFFFF
    color_yellow = 0xFF0F
    color_popup_background = 0x31E8  # Popup background color
    color_background_grey = 0x1145  # Dark grey background color
    color_background_black = 0x0841  # Black background color
    color_background_red = 0xF00F  # Red background color
    color_popup_text = 0xD6BA  # Popup font_ background color
    color_line = 0x3A6A  # Split line color
    Rectangle_color = 0xEE2F  # Blue square cursor color
    Percent_color = 0xFE29  # Percentage color
    BarFill_color = 0x10E4  # Fill color of progress bar
    Selected_color = 0x33BB  # Selected color

    MENU_CHAR_LIMIT = 24

    MOTION_CASE_RATE = 1
    MOTION_CASE_ACCEL = 2
    MOTION_CASE_JERK = MOTION_CASE_ACCEL + 0
    MOTION_CASE_STEPS = MOTION_CASE_JERK + 1
    MOTION_CASE_TOTAL = MOTION_CASE_STEPS

    PREPARE_CASE_MOVE = 1
    PREPARE_CASE_DISA = 2
    PREPARE_CASE_HOME = 3
    PREPARE_CASE_ZOFF = PREPARE_CASE_HOME + 1
    PREPARE_CASE_PLA = PREPARE_CASE_ZOFF + 1
    PREPARE_CASE_TPU = PREPARE_CASE_PLA + 1
    PREPARE_CASE_COOL = PREPARE_CASE_TPU + 1
    PREPARE_CASE_LANG = PREPARE_CASE_COOL + 0
    PREPARE_CASE_TOTAL = PREPARE_CASE_LANG

    CONTROL_CASE_TEMP = 1
    CONTROL_CASE_MOVE = 2
    CONTROL_CASE_INFO = 3
    CONTROL_CASE_TOTAL = 3

    TUNE_CASE_SPEED = 1
    TUNE_CASE_TEMP = TUNE_CASE_SPEED + 1
    TUNE_CASE_BED = TUNE_CASE_TEMP + 1
    TUNE_CASE_FAN = TUNE_CASE_BED + 0
    TUNE_CASE_ZOFF = TUNE_CASE_FAN + 1
    TUNE_CASE_TOTAL = TUNE_CASE_ZOFF

    TEMP_CASE_TEMP = 0 + 1
    TEMP_CASE_BED = TEMP_CASE_TEMP + 1
    TEMP_CASE_FAN = TEMP_CASE_BED + 0
    TEMP_CASE_PLA = TEMP_CASE_FAN + 1
    TEMP_CASE_TPU = TEMP_CASE_PLA + 1
    TEMP_CASE_TOTAL = TEMP_CASE_TPU

    PREHEAT_CASE_TEMP = 0 + 1
    PREHEAT_CASE_BED = PREHEAT_CASE_TEMP + 1
    PREHEAT_CASE_FAN = PREHEAT_CASE_BED + 0
    PREHEAT_CASE_SAVE = PREHEAT_CASE_FAN + 1
    PREHEAT_CASE_TOTAL = PREHEAT_CASE_SAVE

    def __init__(self, config):
        self.printer = config.get_printer()
        self.config = config
        self.mutex = self.printer.get_reactor().mutex()
        self.name = config.get_name()
        self.reactor = self.printer.get_reactor()
        self._logging = config.getboolean("logging", False)
        self.gcode = self.printer.lookup_object("gcode")
        self.printer.register_event_handler("klippy:ready", self.handle_ready)
        self.encoder_state = self.ENCODER_DIFF_NO
        language = config.get("language", "english")
        self.selected_language = self.languages[language]
        # custom tjc.tft (stored pages, Arabic): picture index map shipped next to this module
        self.fl_pics = {}
        # custom_tft_language: the second language of the flashed screen file (one file per language)
        self.lang2 = config.getchoice("custom_tft_language", {k: k for k in self.TFT_LANGS}, "arabic")
        self.lang2_code, self.lang2_rtl = self.TFT_LANGS[self.lang2][0], self.lang2 == "arabic"
        if config.getboolean("custom_tft", False):
            import json as _json
            pth = os.path.join(os.path.dirname(os.path.abspath(__file__)), "e3v3se_pages.json")
            try:
                # Russian and French files keep their own stock labels where the pages normally live,
                # so the builder moves the pages by TFT_LANGS[..][1]
                off = self.TFT_LANGS[self.lang2][1]
                self.fl_pics = {k: v + off for k, v in _json.load(open(pth)).items()}
            except Exception:
                logging.exception("e3v3se_display: custom_tft set but %s unreadable", pth)
        self.ui_lang = "en"
        self.rtl = False

        # Manual probe feature
        self.manual_probe = None
        self.manual_probe_step_index = 0
        self.stepper_z = config.getsection("stepper_z")

        # Custom macro feature
        self.custom_macros = []

        # register for key events
        E3V3SEMenuKeys(config, self.key_event)

        # Message popup feature
        self.display_status = None
        self.last_display_status = None
        self.printer.register_event_handler("klippy:notify_mcu_error", self.handle_mcu_error)

        # Icon finder feature
        self.gcode.register_command("ENDER_SE_DISPLAY_ICON_FINDER", self.cmd_IconFinder, desc="Icon Finder")

        # link speed: fast_baud (e.g. 230400) is negotiated at every start (fl_baud_check): the
        # choice lives in save_variables so a firmware restart can switch the MCU side
        # target speed: fast_baud if set, else 115200. The check runs at every start either way,
        # so removing fast_baud brings the panel back to 115200 by itself (no dark screen)
        # bridge_buffer: the board firmware's serial-bridge buffer size. Read from the MCU when the
        # firmware reports it (SERIAL_BRIDGE_RX_BUFF_SIZE); this option is only for boards whose
        # firmware has the large buffer but does not report it.
        self.bridge_buffer_cfg = self.config.getint("bridge_buffer", 0)
        self.fast_baud_cfg = self.config.getint("fast_baud", -1)
        self.fast_baud = self.fast_baud_cfg if self.fast_baud_cfg > 0 else 115200
        self.link_baud = self.config.getint("baud", 115200)
        self._link_state_path = None
        try:
            sv = self.printer.load_object(self.config, "save_variables")
            b = int(sv.allVariables.get("display_baud", self.link_baud))
            if b in (115200, 230400):
                self.link_baud = b
            self._link_state_path = os.path.join(os.path.dirname(os.path.expanduser(sv.filename)), "e3v3se_link.json")
        except Exception:
            logging.exception("e3v3se_display: display_baud unreadable, using %d", self.link_baud)
        # power loss = the panel rebooted at 115200: start there directly (saves one firmware
        # restart per power-on). A clean stop records "clean"; a power cut / lost MCU does not.
        st = self._link_state()
        self._power_loss = st is not None and not st.get("clean")
        if self._power_loss and self.link_baud != 115200:
            logging.info("e3v3se_display: last stop was not clean (power loss?): starting at 115200")
            self.link_baud = 115200
        self._next_baud = None
        self._mcu_lost = False
        self.printer.register_event_handler("klippy:disconnect", self._link_disconnect)
        self.printer.register_event_handler("klippy:shutdown", self._link_shutdown)
        self.config._e3_baud_override = self.link_baud
        self.serial_bridge = E3V3SEPrinterSerialBridge(self.config)

        self.serial_bridge.register_callback(
            self._handle_serial_bridge_response)

        self.lcd = TJC3224_LCD(self.serial_bridge)
        if hasattr(self.lcd, "attach_reactor"):
            self.lcd.attach_reactor(self.printer.get_reactor())
        self.checkkey = self.MainMenu
        self.pd = PrinterData(config)
        self.rd_job = JobInfo(self.printer.get_reactor(), self.fl_gcode_dir, on_ready=self.fl_job_ready)
        self.mp_setup()
        self.rd_layers = LayerPreview(self.printer.get_reactor(), on_ready=self.fl_layers_ready)
        self.gcode.register_command("DISPLAY_FLASH", self.cmd_DISPLAY_FLASH,
                                    desc="DISPLAY_FLASH FILE=<tjc.tft> [PROBE_ONLY=1] (upload screen firmware, printer idle)")
        self.gcode.register_command("DISPLAY_SHOW", self.cmd_DISPLAY_SHOW,
                                    desc="Draw a page for inspection (no press): PAGE=home|preview|macros|objects|print|more [FILE=] [SUB=]")
        self.gcode.register_command("DISPLAY_LANGUAGE", self.cmd_DISPLAY_LANGUAGE,
                                    desc="DISPLAY_LANGUAGE LANG=en|ar (custom tjc.tft)")
        self.gcode.register_command("DISPLAY_RAW", self.cmd_DISPLAY_RAW,
                                    desc="DISPLAY_RAW TEXT=<tjc instruction> | HEX=.. [WAIT=s] (debug)")
        self.gcode.register_command("DISPLAY_TX", self.cmd_DISPLAY_TX,
                                    desc="DISPLAY_TX BUDGET=<bytes per 10 ms> [PERIOD=s] (debug)")
        self.gcode.register_command("DISPLAY_KEY", self.cmd_DISPLAY_KEY,
                                    desc="DISPLAY_KEY KEY=up|down|click|long_click [COUNT=n] (remote knob)")
        self.gcode.register_command("DISPLAY_REDRAW", self.cmd_DISPLAY_REDRAW,
                                    desc="Redraw the home screen (debug)")
        self.gcode.register_command("DISPLAY_PROBE", self.cmd_DISPLAY_PROBE,
                                    desc="Draw a font/palette test pattern on the screen for 30 s")
        self.obj_sel = self.obj_top = 0

        # live values twice a second (was 1 s); every counter below is in seconds, not ticks
        self._update_interval = 0.5
        self._update_timer = self.reactor.register_timer(self.EachMomentUpdate)

    def key_event(self, key, eventtime):
        if getattr(self, "_flashing", False):
            return
        self.log("key_event %s (screen %s)" % (key, self.checkkey))
        try:
            if getattr(self.lcd, "key_t", None) is None:   # oldest unanswered press (worst case)
                self.lcd.key_t = self.reactor.monotonic()  # on-panel key -> drawn timing (DISPLAY_TX)
        except Exception:
            pass
        if key == 'click':
            self.encoder_state = self.ENCODER_DIFF_ENTER
        elif key == 'long_click':
            self.encoder_state = self.ENCODER_DIFF_LONG_ENTER
        elif key == 'up':
            self.encoder_state = self.ENCODER_DIFF_CCW
        elif key == 'down':
            self.encoder_state = self.ENCODER_DIFF_CW
        elif key == 'fast_up':
            self.encoder_state = self.ENCODER_DIFF_FAST_CCW
        elif key == 'fast_down':
            self.encoder_state = self.ENCODER_DIFF_FAST_CW

        page0 = self.checkkey
        bulk0 = len(getattr(self.lcd, "_bulk", []) or [])
        self.encoder_has_data()
        if self.checkkey != page0 and bulk0 and hasattr(self.lcd, "_bulk"):
            # page changed: drop low-priority drawing (thumbnail / layer map) queued by the
            # previous page, keep anything the new page queued itself
            del self.lcd._bulk[:bulk0]
            self.lcd._bulk_pal_ok = False
        # a stock page entered from a full-screen page (home / print / preview) clears only the
        # menu area: repaint its status bar right away instead of waiting for a value to change
        blocklist = (self.MainMenu, self.MessagePopup, self.Misc, self.ManualProbeProcess,
                     self.IconFinder, self.PrintProcess, self.print_preview, self.ObjectsPage, self.MacrosPage,
                     self.LanguagePage, self.MorePage)
        if self.checkkey not in blocklist and not getattr(self.lcd, "status_valid", True):
            self.Draw_Status_Area()

    def get_encoder_state(self):
        last_state = self.encoder_state
        self.encoder_state = self.ENCODER_DIFF_NO
        return last_state

    def _handle_serial_bridge_response(self, data):
        byte_debug = ' '.join(['0x{:02x}'.format(byte) for byte in data])
        self.log("Received message: " + byte_debug)
        if hasattr(self.lcd, "on_rx"):
            self.lcd.on_rx(data)               # reply-paced picture dips
        rx = getattr(self, "_raw_rx", None)
        if rx is not None:
            rx.extend(data)
            tl = getattr(self, "_raw_rx_t", None)
            if tl is not None:
                tl.append((self.reactor.monotonic() - self._raw_t0, bytes(data)))

    def cmd_DISPLAY_RAW(self, gcmd):
        """Debug: send a native TJC instruction (TEXT + FF FF FF) or raw HEX, then report what
        the screen sends back within WAIT seconds."""
        if gcmd.get("TEXT", None) is not None:
            payload = gcmd.get("TEXT").encode("latin-1") + b"\xff\xff\xff"
        else:
            payload = bytes.fromhex(gcmd.get("HEX"))
        wait = gcmd.get_float("WAIT", 0.5, minval=0.05, maxval=5.0)
        self._raw_rx = bytearray()
        self._raw_rx_t = []                      # (seconds after send, bytes) per arrival
        self._raw_t0 = self.reactor.monotonic()
        self.lcd._txq += payload
        self.reactor.update_timer(self.lcd._tx_timer, max(self.reactor.monotonic(), self.lcd._tx_next_ok))
        self.reactor.pause(self.reactor.monotonic() + wait)
        rx, self._raw_rx = bytes(self._raw_rx), None
        tl, self._raw_rx_t = self._raw_rx_t, None
        gcmd.respond_info("DISPLAY_RAW sent %d B, received %d B: %s %r | arrivals %s" % (
            len(payload), len(rx), rx.hex(" "), rx, " ".join("%.0fms:%s" % (t * 1000, b.hex()) for t, b in tl)))

    def cmd_IconFinder(self, gcmd):
        self.checkkey = self.IconFinder
        self.select_icon_finder.reset()
        self.Clear_Screen()
        self.Draw_IconFinder()

    def send_text(self, text):
        self.serial_bridge.send_text(text)

    def _screen_update(self, eventtime):
        self.pd.update_variable()
        return eventtime + self._update_interval

    def _screen_init(self, eventtime):
        self.reactor.update_timer(
            self._update_timer, eventtime + self._update_interval)
        return self.reactor.NEVER

    def handle_ready(self):
        self.pd.handle_ready()
        self._apply_bridge_buffer()
        # until a clean stop says otherwise, assume this run ends by a power cut
        self._link_state_write(False, self.link_baud)
        self.reactor.register_timer(self._reset_screen, self.reactor.monotonic())
        if getattr(self, "fast_baud", 0):          # always set (target 115200 without fast_baud)
            self.reactor.register_timer(self.fl_baud_check, self.reactor.monotonic() + 4.0)

        # Message popup feature
        try:
            self.display_status = self.printer.lookup_object("display_status", default=None)
            if self.display_status is None and "M117" not in self.gcode.ready_gcode_handlers:
                self.gcode.register_command("M117", self.cmd_M117)
        except Exception as e: 
            self.error("Error registering M117: %s" % e)

    # ---- link speed negotiation -----------------------------------------------------------------
    def _apply_bridge_buffer(self):
        """Pick the send rate from the board's serial-bridge buffer: large (255 B) firmware gets the
        full rate and 230400 baud by default; stock firmware stays at the safe 48 B/10 ms, 115200."""
        size = self.bridge_buffer_cfg
        if not size:
            try:
                size = int(self.serial_bridge.mcu.get_constants().get("SERIAL_BRIDGE_RX_BUFF_SIZE", 0))
            except Exception:
                size = 0
        size = size or 192
        lcd = self.lcd
        big = size >= 255
        if big:
            lcd.TX_BUDGET = lcd.TX_BUDGET_FULL
            if self.fast_baud_cfg < 0:            # not set: use 230400 on capable firmware
                self.fast_baud = 230400
        else:
            lcd.TX_BUDGET = min(lcd.TX_BUDGET, 48)
            lcd.TX_BUDGET_FAST = lcd.TX_BUDGET
            if self.fast_baud > 115200:
                logging.info("e3v3se_display: board bridge buffer %d B: fast_baud needs firmware with "
                             "the 255 B buffer, staying at 115200", size)
                self.fast_baud = 115200
        if self.fast_baud > 115200 and self.printer.lookup_object("save_variables", None) is None:
            logging.info("e3v3se_display: fast_baud needs a [save_variables] section, staying at 115200")
            self.fast_baud = 115200
        logging.info("e3v3se_display: bridge buffer %d B, send budget %d B/10 ms, target %d baud",
                     size, lcd.TX_BUDGET, self.fast_baud)

    def _link_state(self):
        try:
            import json as _json
            return _json.load(open(self._link_state_path))
        except Exception:
            return None

    def _link_state_write(self, clean, baud):
        if not self._link_state_path:
            return
        try:
            import json as _json
            tmp = self._link_state_path + ".tmp"
            with open(tmp, "w") as f:
                _json.dump({"clean": bool(clean), "baud": int(baud)}, f)
            os.replace(tmp, self._link_state_path)
        except Exception:
            logging.exception("e3v3se_display: link state write failed")

    def _link_shutdown(self):
        try:
            msg = self.printer.get_state_message()
            msg = msg[0] if isinstance(msg, tuple) else msg
        except Exception:
            msg = ""
        if "Lost communication" in str(msg) or "mcu" in str(msg).lower() and "lost" in str(msg).lower():
            self._mcu_lost = True              # printer power cut: the panel reboots at 115200
            self._link_state_write(False, 115200)

    def _link_disconnect(self):
        if not self._mcu_lost:
            self._link_state_write(True, self._next_baud or self.link_baud)

    def _baud_idle(self):
        try:
            st = self.printer.lookup_object("print_stats").get_status(self.reactor.monotonic()).get("state")
        except Exception:
            st = None
        return st in (None, "standby", "complete", "cancelled", "error") and not getattr(self, "_flashing", False)

    def fl_baud_check(self, eventtime):
        """Start-up: is the panel answering at link_baud? No -> it is at the other speed (e.g. a
        power-on reset it to 115200): store the other speed, firmware restart. Yes at 115200 and
        fast_baud set -> move the panel to fast_baud, store it, firmware restart. Bounded tries."""
        lcd = self.lcd
        if not hasattr(lcd, "_txq") or not hasattr(lcd, "serial"):
            return self.reactor.NEVER             # test doubles: nothing to negotiate
        if eventtime and getattr(self, "_baud_t0", None) is None:
            # raw bytes must never land inside a dip in flight (a start-up check during
            # streamed native thumbnail chunks left the panel hung): quiet the queue first
            busy = bool(lcd._txq) or bool(getattr(lcd, "_bulk", None)) or bool(getattr(lcd, "_nbulk", None)) \
                or getattr(lcd, "_ack", None) is not None
            if busy and getattr(self, "_baud_wait", 0) < 50:
                self._baud_wait = getattr(self, "_baud_wait", 0) + 1
                lcd.cancel_bulk()
                return eventtime + 0.1
            self._baud_t0 = eventtime
            lcd.dwin_last = None
            # in case a restart cut a dip in half: end any partial native command, then leave
            # native mode (harmless in normal mode)
            lcd._raw_write(lcd.NATIVE_END + lcd.NATIVE_END + lcd.NATIVE_BACK)
            if hasattr(self.reactor, "pause"):
                self.reactor.pause(self.reactor.monotonic() + 0.15)
            lcd._raw_write(lcd.HANDSHAKE)
            return eventtime + 1.5           # 0.6 s gave false "no answer" right after a start
        ok = getattr(lcd, "dwin_last", None) is not None
        sv = None
        try:
            sv = self.printer.lookup_object("save_variables").allVariables
        except Exception:
            pass
        tries = int((sv or {}).get("display_baud_tries", 0))
        if getattr(self, "_power_loss", False) and tries >= 3 and not getattr(self, "_tries_reset", False):
            tries, self._tries_reset = 0, True     # a power cycle earns a fresh set of tries
        other = 230400 if self.link_baud == 115200 else 115200
        if ok:
            self.panel_ok = True
            logging.info("e3v3se_display: panel answers at %d baud", self.link_baud)
            if (sv or {}).get("display_baud_hold") and self.link_baud == 115200:
                return self.reactor.NEVER         # DISPLAY_FLASH pending: stay at 115200
            if self.link_baud == self.fast_baud:
                if tries:
                    self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_baud_tries VALUE=0")
                if self.link_baud > 115200:
                    lcd.TX_BUDGET = int(lcd.TX_BUDGET_FAST)
                return self.reactor.NEVER
            if sv is None:
                return self.reactor.NEVER         # cannot store the speed: stay where it answers
            if tries >= 3:
                # a move did not stick 3 times (restart loop): stay where it answers
                logging.warning("e3v3se_display: panel would not move to %d baud (%d tries); staying at %d",
                                self.fast_baud, tries, self.link_baud)
                return self.reactor.NEVER
            if self._baud_idle():
                logging.info("e3v3se_display: moving the panel to %d baud", self.fast_baud)
                # baud= switches the panel now (bauds= did not, and the panel boots at 115200
                # regardless of it: tested on two real power cycles)
                lcd._raw_write(lcd.NATIVE_EXIT + b"baud=%d" % self.fast_baud + lcd.NATIVE_END)
                if hasattr(self.reactor, "pause"):
                    self.reactor.pause(self.reactor.monotonic() + 0.2)
                self._next_baud = self.fast_baud
                self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_baud VALUE=%d\nSAVE_VARIABLE VARIABLE=display_baud_tries VALUE=%d\nRESTART"
                                  % (self.fast_baud, tries + 1))
            return self.reactor.NEVER
        if sv is None:
            # no [save_variables]: nothing can carry a speed across a restart, so never restart
            logging.warning("e3v3se_display: panel silent at %d baud", self.link_baud)
            return self.reactor.NEVER
        if tries >= 3:
            # silent at both speeds (not connected, or busy): park at 115200, the speed the panel
            # boots at, from the next start on. No restart now; retrying needs display_baud_tries=0
            logging.warning("e3v3se_display: panel silent at both speeds (%d tries); next start at 115200",
                            tries)
            if self.link_baud != 115200:
                self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_baud VALUE=115200")
            return self.reactor.NEVER
        if self._baud_idle():
            logging.warning("e3v3se_display: no answer at %d baud, retrying at %d", self.link_baud, other)
            self._next_baud = other
            self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_baud VALUE=%d\nSAVE_VARIABLE VARIABLE=display_baud_tries VALUE=%d\nRESTART"
                              % (other, tries + 1))
        return self.reactor.NEVER

    def handle_mcu_error(self, *args):
        # klippy:notify_mcu_error passes (msg, details); the old signature crashed Klipper here
        try:
            msg = self.printer.get_state_message()
            if isinstance(msg, tuple):  # newer Klipper returns (message, category)
                msg = msg[0]
            self.show_popup(msg)
        except Exception as e:
            self.error("Could not show MCU error popup: %s" % e)

    def cmd_M117(self, gcmd):
        msg = gcmd.get_raw_command_parameters() or None
        if msg is not None:
            self.show_popup(msg)
        
    def _reset_screen(self, eventtime):
        self.log("Reset")
        # lcdExit() turns the backlight off on every Klipper shutdown/restart; nothing turned it
        # back on, so a restart whose last frame reached the panel left the screen dark
        try:
            self.lcd.set_backlight_brightness(40)
            self.is_dimmed = False
            self.time_since_movement = 0
        except Exception:
            logging.exception("e3v3se_display: backlight restore failed")
        self.reactor.register_timer(
            self._screen_init, self.reactor.monotonic() + 2.)
        return self.reactor.NEVER

    def is_manual_probe_active(self):
        try:
            self.manual_probe = self.printer.lookup_object("manual_probe")
            if self.manual_probe is not None:
                return self.manual_probe.status["is_active"]
        except:
            pass

        return False

    def lcdExit(self):
        logging.info("Shutting down the LCD")
        self.lcd.set_backlight_brightness(0)

    def MBASE(self, L):
        return 45 + self.MLINE * L

    def HMI_StartFrame(self, with_update):
        self.Clear_Screen()
        self.last_status = self.pd.status
        if self.pd.status == "printing":
            self.Goto_PrintProcess()
            self.Draw_Status_Area(with_update)
        elif self.pd.status in ["operational", "complete", "standby", "cancelled"]:
            self.Goto_MainMenu()
        else:
            self.Goto_MainMenu()

    def HMI_MainMenu(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        old = self.select_page.now
        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_page.inc(len(self.FL_ITEMS)):
                self.rd_menu_move(old, self.select_page.now)
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_page.dec():
                self.rd_menu_move(old, self.select_page.now)
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_page.now == 0:  # Print File
                self.checkkey = self.SelectFile
                self.Draw_Print_File_Menu()
            if self.select_page.now == 1:  # Prepare
                self.checkkey = self.Prepare
                self.select_prepare.reset()
                self.index_prepare = self.MROWS
                self.Draw_Prepare_Menu()
            if self.select_page.now == 2:  # Control
                self.checkkey = self.Control
                self.select_control.reset()
                self.index_control = self.MROWS
                self.Draw_Control_Menu()
            if self.select_page.now == 4:  # More (Fluidd features; Macros inside)
                self.Goto_More("hub")
                return
            if self.select_page.now == 3:  # Leveling or Info
                if self.pd.HAS_ONESTEP_LEVELING:
                    self.checkkey = self.Misc
                    self.Clear_Screen()
                    self.Draw_Misc_Menu()
                else:
                    self.checkkey = self.Info
                    self.Draw_Info_Menu()

    def HMI_SelectFile(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        fullCnt = len(self.pd.GetFiles())

        if (encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW) and fullCnt:
            if self.select_file.inc(1 + fullCnt):
                itemnum = self.select_file.now - 1  # -1 for "Back"
                if (
                    self.select_file.now > self.MROWS
                    and self.select_file.now > self.index_file
                ):  # Cursor past the bottom
                    self.index_file = self.select_file.now  # New bottom line
                    self.Scroll_Menu(self.scroll_up)
                    self.Draw_SDItem(
                        itemnum, self.MROWS
                    )  # Draw and init the shift name
                else:
                    self.Move_Highlight(
                        1, self.select_file.now + self.MROWS - self.index_file
                    )  # Just move highlight
        elif (encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW) and fullCnt:
            if self.select_file.dec():
                itemnum = self.select_file.now - 1  # -1 for "Back"
                if (
                    self.select_file.now < self.index_file - self.MROWS
                ):  # Cursor past the top
                    self.index_file -= 1  # New bottom line
                    self.Scroll_Menu(self.scroll_down)
                    if self.index_file == self.MROWS:
                        self.Draw_Back_First()
                    else:
                        self.Draw_SDItem(
                            itemnum, 0
                        )  # Draw the item (and init shift name)
                else:
                    self.Move_Highlight(
                        -1, self.select_file.now + self.MROWS - self.index_file
                    )  # Just move highlight
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_file.now == 0:  # Back
                if self.pd.subdirIndex == 0:
                    self.select_page.set(0)
                    self.Goto_MainMenu()
                else:
                    self.pd.fileListBack()
                    self.Redraw_SD_List()
            else:
                if self.pd.selectFile(self.select_file.now - 1):
                    self.pd.openFile(self.pd.fl[self.select_file.now - 1])

                    self.select_print.reset()
                    self.select_file.reset()

                    self.checkkey = self.print_preview
                    self.Draw_Print_Preview()
                else:
                    self.Redraw_SD_List()

    def HMI_Misc(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        custom_macro_count = len(self.custom_macros)

        if (encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW) and custom_macro_count:
            if self.select_misc.inc(1 + custom_macro_count):
                index = self.select_misc.now - 1 # -1 for "Back"
                if self.select_misc.now > self.MROWS and self.select_misc.now > self.index_misc:
                    # Cursor past the last item, scroll up
                    self.index_misc = self.select_misc.now
                    self.Scroll_Menu(self.scroll_up)
                    self.Draw_CustomMacroItem(index, self.MROWS)
                else:
                    self.Move_Highlight(1, self.select_misc.now + self.MROWS - self.index_misc)# Move highlight
        elif (encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW) and custom_macro_count:
            if self.select_misc.dec():
                index = self.select_misc.now - 1 # -1 for "Back"
                if self.select_misc.now < self.index_misc - self.MROWS:
                    # Cursor past the first item, scroll down
                    self.index_misc -= 1
                    self.Scroll_Menu(self.scroll_down)
                    if self.index_misc == self.MROWS:
                        self.Draw_Back_First()
                    else:
                        self.Draw_CustomMacroItem(index, 0)
                else:
                    self.Move_Highlight(-1, self.select_misc.now + self.MROWS - self.index_misc)# Move highlight
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_misc.now == 0: # Back
                self.select_misc.set(0)
                self.Goto_MainMenu()
            else:
                macro = self.custom_macros[self.select_misc.now - 1]
                self.log("Running custom macro '%s'" % macro["id"])

                try:
                    self.gcode.run_script_from_command(macro["gcode"])
                except Exception as e:
                    self.error("Error running custom macro '%s': %s" % (macro["id"], e))
                    self.gcode.respond_info("Error running custom macro '%s': %s" % (macro["id"], e))
                    self.show_popup("Error: %s" % e)

    def HMI_Prepare(self):
        """
        This function handles the logic for scrolling through the prepare menu options,
        selecting different actions, and executing the corresponding actions based on user input.
        """
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_prepare.inc(1 + self.PREPARE_CASE_TOTAL):
                if (
                    self.select_prepare.now > self.MROWS
                    and self.select_prepare.now > self.index_prepare
                ):
                    self.index_prepare = self.select_prepare.now

                    # Scroll up and draw a blank bottom line
                    self.Scroll_Menu(self.scroll_up)
                    self.Draw_Menu_Icon(
                        self.MROWS, self.icon_axis + self.select_prepare.now - 1
                    )

                    # Draw "More" icon for sub-menus
                    if self.index_prepare < 7:
                        self.Draw_More_Icon(self.MROWS - self.index_prepare + 1)

                    if self.pd.HAS_HOTEND:
                        if self.index_prepare == self.PREPARE_CASE_TPU:
                            self.Item_Prepare_TPU(self.MROWS)
                    if self.pd.HAS_PREHEAT:
                        if self.index_prepare == self.PREPARE_CASE_COOL:
                            self.Item_Prepare_Cool(self.MROWS)
                else:
                    self.Move_Highlight(
                        1, self.select_prepare.now + self.MROWS - self.index_prepare
                    )
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_prepare.dec():
                if self.select_prepare.now < self.index_prepare - self.MROWS:
                    self.index_prepare -= 1
                    self.Scroll_Menu(self.scroll_down)

                    if self.index_prepare == self.MROWS:
                        self.Draw_Back_First()
                    else:
                        self.Draw_Menu_Line(
                            0, self.icon_axis + self.select_prepare.now - 1
                        )

                    if self.index_prepare < 7:
                        self.Draw_More_Icon(self.MROWS - self.index_prepare + 1)

                    if self.index_prepare == 6:
                        self.Item_Prepare_Move(0)
                    elif self.index_prepare == 7:
                        self.Item_Prepare_Disable(0)
                    elif self.index_prepare == 8:
                        self.Item_Prepare_Home(0)
                else:
                    self.Move_Highlight(
                        -1, self.select_prepare.now + self.MROWS - self.index_prepare
                    )

        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_prepare.now == 0:  # Back
                self.select_page.set(1)
                self.Goto_MainMenu()

            elif self.select_prepare.now == self.PREPARE_CASE_MOVE:  # Axis move
                self.checkkey = self.AxisMove
                self.select_axis.reset()
                self.Draw_Move_Menu()
                self.pd.sendGCode("G92 E0")
                self.pd.current_position.e = self.pd.HMI_ValueStruct.Move_E_scale = 0
            elif self.select_prepare.now == self.PREPARE_CASE_DISA:  # Disable steppers
                self.pd.sendGCode("M84")
            elif self.select_prepare.now == self.PREPARE_CASE_HOME:  # Homing
                self.checkkey = self.Last_Prepare
                self.index_prepare = self.MROWS
                self.pd.current_position.homing()
                self.pd.HMI_flag.home_flag = True
                self.Popup_Window_Home()
                self.pd.sendGCode("G28")
            elif self.select_prepare.now == self.PREPARE_CASE_ZOFF:  # Z-offset
                self.checkkey = self.Homeoffset

                self.pd.HMI_ValueStruct.show_mode = -4

                self.lcd.draw_signed_float(
                    True,
                    self.lcd.font_8x8,
                    self.color_white,
                    self.color_background_black,
                    2,
                    3,
                    175,
                    self.MBASE(self.PREPARE_CASE_ZOFF + self.MROWS - self.index_prepare)
                    - 10,
                    self.pd.HMI_ValueStruct.offset_value,
                )

                self.EncoderRateLimit = False

            elif self.select_prepare.now == self.PREPARE_CASE_PLA:  # PLA preheat
                self.pd.preheat("PLA")

            elif self.select_prepare.now == self.PREPARE_CASE_TPU:  # TPU preheat
                self.pd.preheat("TPU")

            elif self.select_prepare.now == self.PREPARE_CASE_COOL:  # Cool
                self.pd.zero_fan_speeds()
                self.pd.disable_all_heaters()

            elif self.select_prepare.now == self.PREPARE_CASE_LANG:  # Toggle Language
                #self.HMI_ToggleLanguage()
                self.Draw_Prepare_Menu()

    def HMI_Control(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_control.inc(1 + self.CONTROL_CASE_TOTAL):
                if (
                    self.select_control.now > self.MROWS
                    and self.select_control.now > self.index_control
                ):
                    self.index_control = self.select_control.now
                    self.Scroll_Menu(self.scroll_up)
                    self.Draw_Menu_Icon(
                        self.MROWS, self.icon_temperature + self.index_control - 1
                    )
                    self.Draw_More_Icon(
                        self.CONTROL_CASE_TEMP + self.MROWS - self.index_control
                    )  # Temperature >
                    self.Draw_More_Icon(
                        self.CONTROL_CASE_MOVE + self.MROWS - self.index_control
                    )  # Motion >
                    if self.index_control > self.MROWS:
                        self.Draw_More_Icon(
                            self.CONTROL_CASE_INFO + self.MROWS - self.index_control
                        )  # Info >
                        self.lcd.move_screen_area(
                            1,
                            0,
                            104,
                            24,
                            114,
                            self.LBLX,
                            self.MBASE(self.CONTROL_CASE_INFO - 1),
                        )
                else:
                    self.Move_Highlight(
                        1, self.select_control.now + self.MROWS - self.index_control
                    )
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_control.dec():
                if self.select_control.now < self.index_control - self.MROWS:
                    self.index_control -= 1
                    self.Scroll_Menu(self.scroll_down)
                    if self.index_control == self.MROWS:
                        self.Draw_Back_First()
                    else:
                        self.Draw_Menu_Line(
                            0, self.icon_temperature + self.select_control.now - 1
                        )
                    self.Draw_More_Icon(
                        0 + self.MROWS - self.index_control + 1
                    )  # Temperature >
                    self.Draw_More_Icon(
                        1 + self.MROWS - self.index_control + 1
                    )  # Motion >
                else:
                    self.Move_Highlight(
                        -1, self.select_control.now + self.MROWS - self.index_control
                    )
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_control.now == 0:  # Back
                self.select_page.set(2)
                self.Goto_MainMenu()
            if self.select_control.now == self.CONTROL_CASE_TEMP:  # Temperature
                self.checkkey = self.TemperatureID
                self.pd.HMI_ValueStruct.show_mode = -1
                self.select_temp.reset()
                self.Draw_Temperature_Menu()
            if self.select_control.now == self.CONTROL_CASE_MOVE:  # Motion
                self.checkkey = self.Motion
                self.select_motion.reset()
                self.Draw_Motion_Menu()
            if self.select_control.now == self.CONTROL_CASE_INFO:  # Info
                self.checkkey = self.Info
                self.Draw_Info_Menu()

    def HMI_FeatureNotAvailable(self):
        """
        Handles the "feature not available" popup.
        This method is called when the user enters a menu that
        is not implemented yet in the display interface. After
        the user presses the confirmation, he needs to go back to
        where he came from.
        """
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        if encoder_state == self.ENCODER_DIFF_ENTER:
            caller = getattr(self, "popup_caller", None)
            if caller == self.Motion:
                self.checkkey = self.Motion
                self.Draw_Motion_Menu()
            else:
                self.Goto_MainMenu()

    def HMI_Info(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        if encoder_state == self.ENCODER_DIFF_ENTER:
            if self.pd.HAS_ONESTEP_LEVELING:
                self.checkkey = self.Control
                self.select_control.set(self.CONTROL_CASE_INFO)
                self.Draw_Control_Menu()
            else:
                self.select_page.set(3)
                self.Goto_MainMenu()

    def HMI_Printing(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        if self.pd.HMI_flag.done_confirm_flag:
            if encoder_state == self.ENCODER_DIFF_ENTER:
                self.pd.HMI_flag.done_confirm_flag = False
                self.dwin_abort_flag = True  # Reset feedrate, return to Home
            return

        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_print.inc(4):
                self.rd_print_buttons()
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_print.dec():
                self.rd_print_buttons()
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_print.now == 0:  # Tune
                self.checkkey = self.Tune
                self.pd.HMI_ValueStruct.show_mode = 0
                self.select_tune.reset()
                self.index_tune = self.MROWS
                self.Draw_Tune_Menu()
            elif self.select_print.now == 1:  # Pause
                if self.pd.HMI_flag.pause_flag:
                    self.show_pause()
                    self.pd.resume_job()
                else:
                    self.pd.HMI_flag.select_flag = True
                    self.checkkey = self.Print_window
                    self.Popup_window_PauseOrStop()
            elif self.select_print.now == 2:  # Stop
                self.pd.HMI_flag.select_flag = True
                self.checkkey = self.Print_window
                self.Popup_window_PauseOrStop()
            elif self.select_print.now == 3:  # Parts (exclude objects + layer preview)
                self.Goto_Objects()

    def HMI_PrintPreview(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        elif encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.select_cancel.set(1)
            self.select_confirm.reset()
            self.Draw_Print_Confirmation_Buttons()
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.select_confirm.set(1)
            self.select_cancel.reset()
            self.Draw_Print_Confirmation_Buttons()
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_confirm.now:
                self.pd.HMI_flag.heat_flag = True
                self.pd.HMI_flag.print_finish = False
                self.pd.HMI_ValueStruct.show_mode = 0

                self.pd.printSelectedFile()
                self.Goto_PrintProcess()
            else:
                self.pd.selectedFile = None
                self.checkkey = self.SelectFile
                self.Draw_Print_File_Menu()
    def HMI_ManualProbe(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO or self.manual_probe == None:
            return

        step = self.MANUAL_PROBE_STEPS[self.manual_probe_step_index]
        current_pos = self.manual_probe.status["z_position"]
        min_z = self.stepper_z.getfloat("position_min", self.pd.Z_MIN_POS, note_valid=False)
        max_z = self.stepper_z.getfloat("position_max", self.pd.Z_MAX_POS, note_valid=False)
        update = False
        error = False

        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if math.floor(current_pos - step) <= min_z:
                self.error(f"Ignoring move '{current_pos - step}' as it is lower than Z limit '{min_z}'!")
                error = True
            else:
                self.gcode.run_script_from_command(f"TESTZ Z=-{step}")
            update = True
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            step = self.MANUAL_PROBE_STEPS[self.manual_probe_step_index]
            if math.ceil(current_pos + step) >= max_z:
                self.error(f"Ignoring move '{current_pos + step}' as it is greater than Z limit '{max_z}'!")
                error = True
            else:
                self.gcode.run_script_from_command(f"TESTZ Z={step}")
            update = True
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            self.manual_probe_step_index = (self.manual_probe_step_index + 1) % len(self.MANUAL_PROBE_STEPS)
            update = True
        elif encoder_state == self.ENCODER_DIFF_LONG_ENTER:
            self.gcode.run_script_from_command("ACCEPT")
            self.Goto_MainMenu()

        if update:
            self.Draw_Manual_Probe_Menu(draw_static_elements=False, draw_error=error)

    def HMI_MessagePopup(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if encoder_state == self.ENCODER_DIFF_ENTER:
            self.checkkey = self.popup_caller
            if self.popup_caller == self.Motion:
                self.Draw_Motion_Menu()
            elif self.popup_caller == self.Misc:
                self.Draw_Misc_Menu()
            elif self.popup_caller == self.Info:
                self.Draw_Info_Menu()
            elif self.popup_caller == self.TemperatureID:
                self.Draw_Temperature_Menu()
            elif self.popup_caller == self.Prepare:
                self.Draw_Prepare_Menu()
            elif self.popup_caller == self.Control:
                self.Draw_Control_Menu()
            elif self.popup_caller == self.Tune:
                self.Draw_Tune_Menu()
            elif self.popup_caller == self.PrintProcess:
                self.Goto_PrintProcess()
            elif self.popup_caller == self.print_preview:
                self.Draw_Print_Preview()
            elif self.popup_caller == self.ObjectsPage:
                self.Goto_Objects()
            elif self.popup_caller == self.MacrosPage:
                self.Goto_Macros()
            else:
                self.Goto_MainMenu()

            self.popup_caller = None

    def HMI_IconFinder(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        
        updated = False
        if encoder_state == self.ENCODER_DIFF_ENTER:
            self.Goto_MainMenu()
        elif encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.select_icon_finder.inc(255)
            updated = True
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.select_icon_finder.dec()
            updated = True

        if updated:
            self.lcd.draw_rectangle(
                1,
                self.color_background_black,
                0, self.HEADER_HEIGHT,
                self.lcd.screen_width,
                self.lcd.screen_height - self.MENU_CHR_W - 15
            )
            self.Draw_IconFinder()

    # Pause and Stop window */
    def HMI_PauseOrStop(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.select_cancel.set(1)
            self.select_confirm.reset()
            self.Draw_Confirm_Cancel_Buttons()
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.select_confirm.set(1)
            self.select_cancel.reset()
            self.Draw_Confirm_Cancel_Buttons()
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_print.now == 1:  # pause window
                if self.pd.HMI_flag.select_flag:
                    self.pd.HMI_flag.pause_action = True
                    self.show_continue()
                    self.pd.pause_job()
                self.Goto_PrintProcess()
            elif self.select_print.now == 2:  # stop window
                if self.pd.HMI_flag.select_flag:
                    self.dwin_abort_flag = True  # Reset feedrate, return to Home
                    self.pd.cancel_job()
                    self.Goto_MainMenu()
                else:
                    self.Goto_PrintProcess()  # cancel stop

    # Tune  */
    def HMI_Tune(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_tune.inc(1 + self.TUNE_CASE_TOTAL):
                if (
                    self.select_tune.now > self.MROWS
                    and self.select_tune.now > self.index_tune
                ):
                    self.index_tune = self.select_tune.now
                    self.Scroll_Menu(self.scroll_up)
                else:
                    self.Move_Highlight(
                        1, self.select_tune.now + self.MROWS - self.index_tune
                    )
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_tune.dec():
                if self.select_tune.now < self.index_tune - self.MROWS:
                    self.index_tune -= 1
                    self.Scroll_Menu(self.scroll_down)
                    if self.index_tune == self.MROWS:
                        self.Draw_Back_First()
                else:
                    self.Move_Highlight(
                        -1, self.select_tune.now + self.MROWS - self.index_tune
                    )
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_tune.now == 0:  # Back
                self.select_print.set(0)
                self.Goto_PrintProcess()
            elif self.select_tune.now == self.TUNE_CASE_SPEED:  # Print speed
                self.checkkey = self.PrintSpeed
                self.pd.HMI_ValueStruct.print_speed = self.pd.feedrate_percentage
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_white,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.TUNE_CASE_SPEED + self.MROWS - self.index_tune) - 8,
                    self.pd.feedrate_percentage,
                )
                self.EncoderRateLimit = False
            elif self.select_tune.now == self.TUNE_CASE_ZOFF:  # z offset
                self.checkkey = self.Homeoffset
                self.lcd.draw_signed_float(
                    True,
                    self.lcd.font_8x8,
                    self.color_white,
                    self.color_background_black,
                    2,
                    3,
                    175,
                    self.MBASE(self.TUNE_CASE_ZOFF) - 10,
                    self.pd.HMI_ValueStruct.offset_value,
                )

    def HMI_PrintSpeed(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.print_speed += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.print_speed -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.print_speed += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.print_speed -= 10

        # Same limits as Marlin: 10..999 %
        self.pd.HMI_ValueStruct.print_speed = _MIN(999, _MAX(10, self.pd.HMI_ValueStruct.print_speed))

        if encoder_state == self.ENCODER_DIFF_ENTER:
            self.checkkey = self.Tune
            self.encoderRate = True
            self.pd.set_feedrate(self.pd.HMI_ValueStruct.print_speed)

        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            200,
            self.MBASE(self.select_tune.now + self.MROWS - self.index_tune) - 8,
            self.pd.HMI_ValueStruct.print_speed,
        )

    def HMI_AxisMove(self):
        """
        Handles the axis movement in the HMI (Human Machine Interface).

        This function checks the encoder state and performs the corresponding action based on the state.
        It updates the display and handles the movement of the X, Y, Z axes, and the extruder.
        """
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        # In case of "nozzle too cold" popup is on the screen
        if self.pd.PREVENT_COLD_EXTRUSION:
            if self.pd.HMI_flag.ETempTooLow_flag:
                # Resuming after "nozzle too cold" popup should clear the flag and draw move menu again
                if encoder_state == self.ENCODER_DIFF_ENTER:
                    self.pd.HMI_flag.ETempTooLow_flag = False
                    self.pd.current_position.e = (
                        self.pd.HMI_ValueStruct.Move_E_scale
                    ) = 0
                    self.Draw_Move_Menu()
                return

        # Avoid flicker by updating only the previous menu
        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_axis.inc(1 + 4):
                self.Move_Highlight(1, self.select_axis.now)
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_axis.dec():
                self.Move_Highlight(-1, self.select_axis.now)
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            selected_line = self.select_axis.now
            if selected_line == 0:  # Back
                self.checkkey = self.Prepare
                self.select_prepare.set(1)
                self.index_prepare = self.MROWS
                self.Draw_Prepare_Menu()
            elif selected_line == 1:  # X axis move
                self.checkkey = self.Move_X
                self.pd.HMI_ValueStruct.Move_X_scale = (
                    self.pd.current_position.x * self.MINUNITMULT
                )
                self.lcd.draw_float_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    1,
                    175,
                    self.MBASE(selected_line) - 10,
                    self.pd.HMI_ValueStruct.Move_X_scale,
                )
                self.EncoderRateLimit = False
            elif selected_line == 2:  # Y axis move
                self.checkkey = self.Move_Y
                self.pd.HMI_ValueStruct.Move_Y_scale = (
                    self.pd.current_position.y * self.MINUNITMULT
                )
                self.lcd.draw_float_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    1,
                    175,
                    self.MBASE(selected_line) - 10,
                    self.pd.HMI_ValueStruct.Move_Y_scale,
                )
                self.EncoderRateLimit = False
            elif selected_line == 3:  # Z axis move
                self.checkkey = self.Move_Z
                self.pd.HMI_ValueStruct.Move_Z_scale = (
                    self.pd.current_position.z * self.MINUNITMULT
                )
                self.lcd.draw_float_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    1,
                    175,
                    self.MBASE(selected_line) - 10,
                    self.pd.HMI_ValueStruct.Move_Z_scale,
                )
                self.EncoderRateLimit = False
            elif selected_line == 4:  # Extruder
                # Check if nozzle is too cold and don't allow extrusion. Popup warning instead
                if self.pd.PREVENT_COLD_EXTRUSION:
                    if (
                        self.pd.thermalManager["temp_hotend"][0]["celsius"]
                        < self.pd.EXTRUDE_MINTEMP
                    ):
                        self.pd.HMI_flag.ETempTooLow_flag = True
                        self.Popup_Window_ETempTooLow()
                        return
                self.checkkey = self.Extruder
                self.pd.HMI_ValueStruct.Move_E_scale = (
                    self.pd.current_position.e * self.MINUNITMULT
                )
                self.lcd.draw_signed_float(
                    False,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    1,
                    175,
                    self.MBASE(selected_line) - 10,
                    self.pd.HMI_ValueStruct.Move_E_scale,
                )
                self.EncoderRateLimit = False

    def HMI_Move_X(self):
        """
        Handles the X axis move logic based on the encoder input.
        """
        encoder_state = self.get_encoder_state()

        if encoder_state == self.ENCODER_DIFF_NO:
            return
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            # Enable change in Move X value, draw text as yellow
            self.checkkey = self.AxisMove
            self.EncoderRateLimit = True
            self.lcd.draw_float_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_yellow,
                self.color_background_black,
                3,
                1,
                175,
                self.MBASE(1) - 10,
                self.pd.HMI_ValueStruct.Move_X_scale,
            )
            self.pd.moveAbsolute("X", self.pd.current_position.x, 5000)

            return
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.Move_X_scale += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.Move_X_scale -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.Move_X_scale += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.Move_X_scale -= 10

        if (
            self.pd.HMI_ValueStruct.Move_X_scale
            < (self.pd.X_MIN_POS) * self.MINUNITMULT
        ):
            self.pd.HMI_ValueStruct.Move_X_scale = (
                self.pd.X_MIN_POS
            ) * self.MINUNITMULT

        if (
            self.pd.HMI_ValueStruct.Move_X_scale
            > (self.pd.X_MAX_POS) * self.MINUNITMULT
        ):
            self.pd.HMI_ValueStruct.Move_X_scale = (
                self.pd.X_MAX_POS
            ) * self.MINUNITMULT

        self.pd.current_position.x = self.pd.HMI_ValueStruct.Move_X_scale / 10
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(1) - 10,
            self.pd.HMI_ValueStruct.Move_X_scale,
        )

    def HMI_Move_Y(self):
        """
        Handles the Y axis move logic based on the encoder input.
        """
        encoder_state = self.get_encoder_state()

        if encoder_state == self.ENCODER_DIFF_NO:
            return
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            self.checkkey = self.AxisMove
            self.EncoderRateLimit = True
            self.lcd.draw_float_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_yellow,
                self.color_background_black,
                3,
                1,
                175,
                self.MBASE(2) - 10,
                self.pd.HMI_ValueStruct.Move_Y_scale,
            )

            self.pd.moveAbsolute("Y", self.pd.current_position.y, 5000)

            return
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.Move_Y_scale += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.Move_Y_scale -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.Move_Y_scale += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.Move_Y_scale -= 10

        if (
            self.pd.HMI_ValueStruct.Move_Y_scale
            < (self.pd.Y_MIN_POS) * self.MINUNITMULT
        ):
            self.pd.HMI_ValueStruct.Move_Y_scale = (
                self.pd.Y_MIN_POS
            ) * self.MINUNITMULT

        if (
            self.pd.HMI_ValueStruct.Move_Y_scale
            > (self.pd.Y_MAX_POS) * self.MINUNITMULT
        ):
            self.pd.HMI_ValueStruct.Move_Y_scale = (
                self.pd.Y_MAX_POS
            ) * self.MINUNITMULT

        self.pd.current_position.y = self.pd.HMI_ValueStruct.Move_Y_scale / 10
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(2) - 10,
            self.pd.HMI_ValueStruct.Move_Y_scale,
        )

    def HMI_Move_Z(self):
        """
        Handles the Z axis move logic based on the encoder input.
        """
        encoder_state = self.get_encoder_state()

        if encoder_state == self.ENCODER_DIFF_NO:
            return
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            self.checkkey = self.AxisMove
            self.EncoderRateLimit = True
            self.lcd.draw_float_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_yellow,
                self.color_background_black,
                3,
                1,
                175,
                self.MBASE(3) - 10,
                self.pd.HMI_ValueStruct.Move_Z_scale,
            )
            self.pd.moveAbsolute("Z", self.pd.current_position.z, 600)

            return
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.Move_Z_scale += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.Move_Z_scale -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.Move_Z_scale += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.Move_Z_scale -= 10

        if (
            self.pd.HMI_ValueStruct.Move_Z_scale
            < (self.pd.Z_MIN_POS) * self.MINUNITMULT
        ):
            self.pd.HMI_ValueStruct.Move_Z_scale = (
                self.pd.Z_MIN_POS
            ) * self.MINUNITMULT

        if (
            self.pd.HMI_ValueStruct.Move_Z_scale
            > (self.pd.Z_MAX_POS) * self.MINUNITMULT
        ):
            self.pd.HMI_ValueStruct.Move_Z_scale = (
                self.pd.Z_MAX_POS
            ) * self.MINUNITMULT

        self.pd.current_position.z = self.pd.HMI_ValueStruct.Move_Z_scale / 10
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(3) - 10,
            self.pd.HMI_ValueStruct.Move_Z_scale,
        )

    def HMI_Move_E(self):
        """
        Handles the Extruder move logic based on the encoder input.
        """
        self.pd.last_E_scale = 0
        encoder_state = self.get_encoder_state()

        if encoder_state == self.ENCODER_DIFF_NO:
            return

        elif encoder_state == self.ENCODER_DIFF_ENTER:
            self.checkkey = self.AxisMove
            self.EncoderRateLimit = True
            self.pd.last_E_scale = self.pd.HMI_ValueStruct.Move_E_scale
            self.lcd.draw_signed_float(
                True,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                1,
                175,
                self.MBASE(4) - 10,
                self.pd.HMI_ValueStruct.Move_E_scale,
            )
            self.pd.moveAbsolute("E", self.pd.current_position.e, 300)
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.Move_E_scale += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.Move_E_scale -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.Move_E_scale += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.Move_E_scale -= 10

        if (self.pd.HMI_ValueStruct.Move_E_scale - self.pd.last_E_scale) > (
            self.pd.EXTRUDE_MAXLENGTH
        ) * self.MINUNITMULT:
            self.pd.HMI_ValueStruct.Move_E_scale = (
                self.pd.last_E_scale + (self.pd.EXTRUDE_MAXLENGTH) * self.MINUNITMULT
            )
        elif (self.pd.last_E_scale - self.pd.HMI_ValueStruct.Move_E_scale) > (
            self.pd.EXTRUDE_MAXLENGTH
        ) * self.MINUNITMULT:
            self.pd.HMI_ValueStruct.Move_E_scale = (
                self.pd.last_E_scale - (self.pd.EXTRUDE_MAXLENGTH) * self.MINUNITMULT
            )
        self.pd.current_position.e = self.pd.HMI_ValueStruct.Move_E_scale / 10
        self.lcd.draw_signed_float(
            True,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(4) - 10,
            self.pd.HMI_ValueStruct.Move_E_scale,
        )

    def HMI_Temperature(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_temp.inc(1 + self.TEMP_CASE_TOTAL):
                self.Move_Highlight(1, self.select_temp.now)
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_temp.dec():
                self.Move_Highlight(-1, self.select_temp.now)
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_temp.now == 0:  # back
                self.checkkey = self.Control
                self.select_control.set(1)
                self.index_control = self.MROWS
                self.Draw_Control_Menu()
            elif self.select_temp.now == self.TEMP_CASE_TEMP:  # Nozzle temperature
                self.checkkey = self.ETemp
                self.pd.HMI_ValueStruct.E_Temp = self.pd.thermalManager["temp_hotend"][
                    0
                ]["target"]
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(1) - 8,
                    self.pd.thermalManager["temp_hotend"][0]["target"],
                )
                self.EncoderRateLimit = False
            elif self.select_temp.now == self.TEMP_CASE_BED:  # Bed temperature
                self.checkkey = self.BedTemp
                self.pd.HMI_ValueStruct.Bed_Temp = self.pd.thermalManager["temp_bed"][
                    "target"
                ]
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(2) - 8,
                    self.pd.thermalManager["temp_bed"]["target"],
                )
                self.EncoderRateLimit = False
            elif self.select_temp.now == self.TEMP_CASE_FAN:  # Fan speed
                self.checkkey = self.FanSpeed
                self.pd.HMI_ValueStruct.Fan_speed = self.pd.thermalManager["fan_speed"][
                    0
                ]
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(3) - 8,
                    self.pd.thermalManager["fan_speed"][0],
                )
                self.EncoderRateLimit = False

            elif self.select_temp.now == self.TEMP_CASE_PLA:  # PLA preheat setting
                self.checkkey = self.PLAPreheat
                self.select_PLA.reset()
                self.pd.HMI_ValueStruct.show_mode = -2

                self.Clear_Main_Window()
                self.lcd.draw_icon(
                    False,
                    self.selected_language,
                    self.icon_TEXT_header_PLA_settings,
                    self.HEADER_HEIGHT,
                    1,
                )

                self.Draw_Back_First()
                i = 1
                self.Draw_Menu_Line_With_Only_Icons(
                    i, self.icon_SetEndTemp, self.icon_TEXT_pla_nozzle_temperature
                )  # PLA nozzle temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_white,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(i) - 8,
                    self.pd.material_preset[0].hotend_temp,
                )
                if self.pd.HAS_HEATED_BED:
                    i += 1
                    self.Draw_Menu_Line_With_Only_Icons(
                        i, self.icon_SetBedTemp, self.icon_TEXT_pla_bed_temperature
                    )  # PLA bed temp
                    self.lcd.draw_int_value(
                        True,
                        True,
                        0,
                        self.lcd.font_8x8,
                        self.color_white,
                        self.color_background_black,
                        3,
                        200,
                        self.MBASE(i) - 8,
                        self.pd.material_preset[0].bed_temp,
                    )
                if self.pd.HAS_FAN:
                    i += 1
                    self.Draw_Menu_Line_With_Only_Icons(
                        i, self.icon_FanSpeed, self.icon_TEXT_pla_fan_speed
                    )  # PLA fan speed
                    self.lcd.draw_int_value(
                        True,
                        True,
                        0,
                        self.lcd.font_8x8,
                        self.color_white,
                        self.color_background_black,
                        3,
                        200,
                        self.MBASE(i) - 8,
                        self.pd.material_preset[0].fan_speed,
                    )
                i += 1
                self.Draw_Menu_Line_With_Only_Icons(
                    i, self.icon_write_eeprom, self.icon_TEXT_save_pla_parameters
                )  # Save PLA configuration
            elif self.select_temp.now == self.TEMP_CASE_TPU:  # TPU preheat setting
                self.checkkey = self.TPUPreheat
                self.select_TPU.reset()
                self.pd.HMI_ValueStruct.show_mode = -3
                self.Clear_Main_Window()
                self.lcd.draw_icon(
                    False,
                    self.selected_language,
                    self.icon_TEXT_header_TPU_settings,
                    self.HEADER_HEIGHT,
                    1,
                )

                self.Draw_Back_First()
                i = 1
                self.Draw_Menu_Line_With_Only_Icons(
                    i, self.icon_SetEndTemp, self.icon_TEXT_tpu_nozzle_temperature
                )  # TPU nozzle temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_white,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(i) - 8,
                    self.pd.material_preset[1].hotend_temp,
                )
                if self.pd.HAS_HEATED_BED:
                    i += 1
                    self.Draw_Menu_Line_With_Only_Icons(
                        i, self.icon_SetBedTemp, self.icon_TEXT_tpu_bed_temperature
                    )  # TPU bed temp
                    self.lcd.draw_int_value(
                        True,
                        True,
                        0,
                        self.lcd.font_8x8,
                        self.color_white,
                        self.color_background_black,
                        3,
                        200,
                        self.MBASE(i) - 8,
                        self.pd.material_preset[1].bed_temp,
                    )
                if self.pd.HAS_FAN:
                    i += 1
                    self.Draw_Menu_Line_With_Only_Icons(
                        i, self.icon_FanSpeed, self.icon_TEXT_tpu_fan_speed
                    )  # TPU fan speed
                    self.lcd.draw_int_value(
                        True,
                        True,
                        0,
                        self.lcd.font_8x8,
                        self.color_white,
                        self.color_background_black,
                        3,
                        200,
                        self.MBASE(i) - 8,
                        self.pd.material_preset[1].fan_speed,
                    )
                i += 1
                self.Draw_Menu_Line_With_Only_Icons(
                    i, self.icon_write_eeprom, self.icon_TEXT_save_tpu_parameters
                )  # Save TPU configuration

    def HMI_PLAPreheatSetting(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        # Avoid flicker by updating only the previous menu
        elif encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_PLA.inc(1 + self.PREHEAT_CASE_TOTAL):
                self.Move_Highlight(1, self.select_PLA.now)
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_PLA.dec():
                self.Move_Highlight(-1, self.select_PLA.now)
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_PLA.now == 0:  # Back
                self.checkkey = self.TemperatureID
                self.select_temp.now = self.TEMP_CASE_PLA
                self.pd.HMI_ValueStruct.show_mode = -1
                self.Draw_Temperature_Menu()
            elif self.select_PLA.now == self.PREHEAT_CASE_TEMP:  # Nozzle temperature
                self.checkkey = self.ETemp
                self.pd.HMI_ValueStruct.E_Temp = self.pd.material_preset[0].hotend_temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.PREHEAT_CASE_TEMP) - 8,
                    self.pd.material_preset[0].hotend_temp,
                )
                self.EncoderRateLimit = False
            elif self.select_PLA.now == self.PREHEAT_CASE_BED:  # Bed temperature
                self.checkkey = self.BedTemp
                self.pd.HMI_ValueStruct.Bed_Temp = self.pd.material_preset[0].bed_temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.PREHEAT_CASE_BED) - 8,
                    self.pd.material_preset[0].bed_temp,
                )
                self.EncoderRateLimit = False
            elif self.select_PLA.now == self.PREHEAT_CASE_FAN:  # Fan speed
                self.checkkey = self.FanSpeed
                self.pd.HMI_ValueStruct.Fan_speed = self.pd.material_preset[0].fan_speed
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.PREHEAT_CASE_FAN) - 8,
                    self.pd.material_preset[0].fan_speed,
                )
                self.EncoderRateLimit = False
            elif (
                self.select_PLA.now == self.PREHEAT_CASE_SAVE
            ):  # Save PLA configuration
                success = self.pd.save_settings()
                #self.HMI_AudioFeedback(success)

    def HMI_TPUPreheatSetting(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        # Avoid flicker by updating only the previous menu
        elif encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_TPU.inc(1 + self.PREHEAT_CASE_TOTAL):
                self.Move_Highlight(1, self.select_TPU.now)
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_TPU.dec():
                self.Move_Highlight(-1, self.select_TPU.now)
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_TPU.now == 0:  # Back
                self.checkkey = self.TemperatureID
                self.select_temp.now = self.TEMP_CASE_TPU
                self.pd.HMI_ValueStruct.show_mode = -1
                self.Draw_Temperature_Menu()

            elif self.select_TPU.now == self.PREHEAT_CASE_TEMP:  # Nozzle temperature
                self.checkkey = self.ETemp
                self.pd.HMI_ValueStruct.E_Temp = self.pd.material_preset[1].hotend_temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.PREHEAT_CASE_TEMP) - 8,
                    self.pd.material_preset[1].hotend_temp,
                )
                self.EncoderRateLimit = False
            elif self.select_TPU.now == self.PREHEAT_CASE_BED:  # Bed temperature
                self.checkkey = self.BedTemp
                self.pd.HMI_ValueStruct.Bed_Temp = self.pd.material_preset[1].bed_temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.PREHEAT_CASE_BED) - 8,
                    self.pd.material_preset[1].bed_temp,
                )
                self.EncoderRateLimit = False
            elif self.select_TPU.now == self.PREHEAT_CASE_FAN:  # Fan speed
                self.checkkey = self.FanSpeed
                self.pd.HMI_ValueStruct.Fan_speed = self.pd.material_preset[1].fan_speed
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(self.PREHEAT_CASE_FAN) - 8,
                    self.pd.material_preset[1].fan_speed,
                )
                self.EncoderRateLimit = False
            elif (
                self.select_TPU.now == self.PREHEAT_CASE_SAVE
            ):  # Save PLA configuration
                success = self.pd.save_settings()
                #self.HMI_AudioFeedback(success)

    def HMI_ETemp(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if self.pd.HMI_ValueStruct.show_mode == -1:
            temp_line = self.TEMP_CASE_TEMP
        elif self.pd.HMI_ValueStruct.show_mode == -2:
            temp_line = self.PREHEAT_CASE_TEMP
        elif self.pd.HMI_ValueStruct.show_mode == -3:
            temp_line = self.PREHEAT_CASE_TEMP
        else:
            temp_line = self.TUNE_CASE_TEMP + self.MROWS - self.index_tune

        if encoder_state == self.ENCODER_DIFF_ENTER:
            self.EncoderRateLimit = True
            if self.pd.HMI_ValueStruct.show_mode == -1:  # temperature
                self.checkkey = self.TemperatureID
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(temp_line) - 8,
                    self.pd.HMI_ValueStruct.E_Temp,
                )
                self.pd.setExtTemp(self.pd.HMI_ValueStruct.E_Temp)
            elif self.pd.HMI_ValueStruct.show_mode == -2:
                self.checkkey = self.PLAPreheat
                self.pd.material_preset[0].hotend_temp = self.pd.HMI_ValueStruct.E_Temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(temp_line) - 8,
                    self.pd.material_preset[0].hotend_temp,
                )
                return
            elif self.pd.HMI_ValueStruct.show_mode == -3:
                self.checkkey = self.TPUPreheat
                self.pd.material_preset[1].hotend_temp = self.pd.HMI_ValueStruct.E_Temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(temp_line) - 8,
                    self.pd.material_preset[1].hotend_temp,
                )
                return
            else:  # tune
                self.checkkey = self.Tune
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(temp_line) - 8,
                    self.pd.HMI_ValueStruct.E_Temp,
                )
                # self.pd.setTargetHotend(self.pd.HMI_ValueStruct.E_Temp, 0)
            return
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.E_Temp += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.E_Temp -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.E_Temp += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.E_Temp -= 10

        # E_Temp limit
        if self.pd.HMI_ValueStruct.E_Temp > self.pd.MAX_E_TEMP:
            self.pd.HMI_ValueStruct.E_Temp = self.pd.MAX_E_TEMP
        if self.pd.HMI_ValueStruct.E_Temp < self.pd.MIN_E_TEMP:
            self.pd.HMI_ValueStruct.E_Temp = self.pd.MIN_E_TEMP
        # E_Temp value
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            3,
            200,
            self.MBASE(temp_line) - 8,
            self.pd.HMI_ValueStruct.E_Temp,
        )

    def HMI_BedTemp(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

        if self.pd.HMI_ValueStruct.show_mode == -1:
            bed_line = self.TEMP_CASE_BED
        elif self.pd.HMI_ValueStruct.show_mode == -2:
            bed_line = self.PREHEAT_CASE_BED
        elif self.pd.HMI_ValueStruct.show_mode == -3:
            bed_line = self.PREHEAT_CASE_BED
        else:
            bed_line = self.TUNE_CASE_TEMP + self.MROWS - self.index_tune

        if encoder_state == self.ENCODER_DIFF_ENTER:
            self.EncoderRateLimit = True
            if self.pd.HMI_ValueStruct.show_mode == -1:  # temperature
                self.checkkey = self.TemperatureID
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(bed_line) - 8,
                    self.pd.HMI_ValueStruct.Bed_Temp,
                )
                self.pd.setBedTemp(self.pd.HMI_ValueStruct.Bed_Temp)
            elif self.pd.HMI_ValueStruct.show_mode == -2:
                self.checkkey = self.PLAPreheat
                self.pd.material_preset[0].bed_temp = self.pd.HMI_ValueStruct.Bed_Temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(bed_line) - 8,
                    self.pd.material_preset[0].bed_temp,
                )
                return
            elif self.pd.HMI_ValueStruct.show_mode == -3:
                self.checkkey = self.TPUPreheat
                self.pd.material_preset[1].bed_temp = self.pd.HMI_ValueStruct.Bed_Temp
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(bed_line) - 8,
                    self.pd.material_preset[1].bed_temp,
                )
                return
            else:  # tune
                self.checkkey = self.Tune
                self.lcd.draw_int_value(
                    True,
                    True,
                    0,
                    self.lcd.font_8x8,
                    self.color_yellow,
                    self.color_background_black,
                    3,
                    200,
                    self.MBASE(bed_line) - 8,
                    self.pd.HMI_ValueStruct.Bed_Temp,
                )
                # self.pd.setTargetHotend(self.pd.HMI_ValueStruct.Bed_Temp, 0)
            return
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.Bed_Temp += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.Bed_Temp -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.Bed_Temp += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.Bed_Temp -= 10

        # Bed_Temp limit
        if self.pd.HMI_ValueStruct.Bed_Temp > self.pd.BED_MAX_TARGET:
            self.pd.HMI_ValueStruct.Bed_Temp = self.pd.BED_MAX_TARGET
        if self.pd.HMI_ValueStruct.Bed_Temp < self.pd.MIN_BED_TEMP:
            self.pd.HMI_ValueStruct.Bed_Temp = self.pd.MIN_BED_TEMP
        # Bed_Temp value
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            3,
            200,
            self.MBASE(bed_line) - 8,
            self.pd.HMI_ValueStruct.Bed_Temp,
        )

    # ---------------------Todo--------------------------------#

    def HMI_Motion(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        if encoder_state == self.ENCODER_DIFF_CW or encoder_state == self.ENCODER_DIFF_FAST_CW:
            if self.select_motion.inc(1 + self.MOTION_CASE_TOTAL):
                self.Move_Highlight(1, self.select_motion.now)
        elif encoder_state == self.ENCODER_DIFF_CCW or encoder_state == self.ENCODER_DIFF_FAST_CCW:
            if self.select_motion.dec():
                self.Move_Highlight(-1, self.select_motion.now)
        elif encoder_state == self.ENCODER_DIFF_ENTER:
            if self.select_motion.now == 0:  # back
                self.checkkey = self.Control
                self.select_control.set(self.CONTROL_CASE_MOVE)
                self.index_control = self.MROWS
                self.Draw_Control_Menu()
            else:
                # Max speed, acceleration and steps per mm menu
                # are not implemented yet. Popup a "feature not
                # available" window and return to motion menu
                # when confirm is pressed.
                self.popup_caller = self.Motion
                self.checkkey = self.FeatureNotAvailable
                self.Draw_FeatureNotAvailable_Popup()

    def HMI_Zoffset(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return
        zoff_line = 0
        if self.pd.HMI_ValueStruct.show_mode == -4:
            zoff_line = self.PREPARE_CASE_ZOFF + self.MROWS - self.index_prepare
        else:
            zoff_line = self.TUNE_CASE_ZOFF + self.MROWS - self.index_tune

        if encoder_state == self.ENCODER_DIFF_ENTER:
            self.EncoderRateLimit = True
            if self.pd.HAS_BED_PROBE:
                self.pd.offset_z(self.dwin_zoffset)
            else:
                self.pd.setZOffset(self.dwin_zoffset)  # manually set

            self.checkkey = (
                self.Prepare if self.pd.HMI_ValueStruct.show_mode == -4 else self.Tune
            )
            self.lcd.draw_signed_float(
                True,
                self.lcd.font_8x8,
                self.color_yellow,
                self.color_background_black,
                2,
                3,
                175,
                self.MBASE(zoff_line) - 10,
                self.pd.HMI_ValueStruct.offset_value,
            )

            return
        elif encoder_state == self.ENCODER_DIFF_CW:
            self.pd.HMI_ValueStruct.offset_value += 1
        elif encoder_state == self.ENCODER_DIFF_CCW:
            self.pd.HMI_ValueStruct.offset_value -= 1
        elif encoder_state == self.ENCODER_DIFF_FAST_CW:
            self.pd.HMI_ValueStruct.offset_value += 10
        elif encoder_state == self.ENCODER_DIFF_FAST_CCW:
            self.pd.HMI_ValueStruct.offset_value -= 10

        if (
            self.pd.HMI_ValueStruct.offset_value
            < (self.pd.Z_PROBE_OFFSET_RANGE_MIN) * 1000
        ):
            self.pd.HMI_ValueStruct.offset_value = (
                self.pd.Z_PROBE_OFFSET_RANGE_MIN * 1000
            )
        elif (
            self.pd.HMI_ValueStruct.offset_value
            > (self.pd.Z_PROBE_OFFSET_RANGE_MAX) * 1000
        ):
            self.pd.HMI_ValueStruct.offset_value = (
                self.pd.Z_PROBE_OFFSET_RANGE_MAX * 1000
            )

        self.last_zoffset = self.dwin_zoffset
        self.dwin_zoffset = self.pd.HMI_ValueStruct.offset_value / 1000.0
        if self.pd.HAS_BED_PROBE:
            self.pd.add_mm("Z", self.dwin_zoffset - self.last_zoffset)

        self.lcd.draw_signed_float(
            True,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            2,
            3,
            175,
            self.MBASE(zoff_line) - 10,
            self.pd.HMI_ValueStruct.offset_value,
        )

    def HMI_MaxSpeed(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_MaxAcceleration(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_MaxJerk(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_Step(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_MaxFeedspeedXYZE(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_MaxAccelerationXYZE(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_MaxJerkXYZE(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return

    def HMI_StepXYZE(self):
        encoder_state = self.get_encoder_state()
        if encoder_state == self.ENCODER_DIFF_NO:
            return


    # --------------------------------------------------------------#

    def Draw_Status_Area(self, with_update=True, partial=False):
        """Status bar. Full requests become in-place updates while the bar is intact (no wipe,
        no flash on menu changes); partial requests become full ones once something else has
        painted over the bar (the LCD layer tracks that)."""
        lcd = self.lcd
        lcd.status_zone_top = self.STATUS_Y + 1
        intact = getattr(lcd, "status_valid", False)
        if hasattr(lcd, "status_valid"):
            partial = intact
        lcd._status_drawing = True
        try:
            self._Draw_Status_Area(partial=partial)
        finally:
            lcd._status_drawing = False
            if hasattr(lcd, "status_valid"):
                lcd.status_valid = True

    def _Draw_Status_Area(self, with_update=True, partial=False):
        # partial=True (1 s tick): only numbers are re-sent, drawn opaque over themselves;
        # the LCD layer drops numbers that did not change. No clearing -> no flashing.
        heat = (self.pd.nozzleIsHeating(), self.pd.bedIsHeating())
        if partial and getattr(self, "_status_heat", None) == heat:
            static = False
        else:
            static = True
        self._status_heat = heat
        if not partial:
          self.lcd.draw_rectangle(
              1,
              self.color_background_black,
              0,
              self.STATUS_Y,
              self.lcd.screen_width,
              self.lcd.screen_height - 1,
          )

        # nozzle temp area
        if not static:
            pass
        elif self.pd.nozzleIsHeating():
            self.lcd.draw_icon(True, self.GIF_ICON, self.icon_nozzle_heating_0, 6, 262)
        else:
            self.lcd.draw_icon(True, self.ICON, self.icon_hotend_temp, 6, 262)

        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow if self.pd.nozzleIsHeating() else self.color_white,
            self.color_background_black,
            3,
            26,
            268,
            self.pd.thermalManager["temp_hotend"][0]["celsius"],
        )
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            26 + 3 * self.STAT_CHR_W + 5,
            268,
            self.pd.thermalManager["temp_hotend"][0]["target"],
        )
        if static or getattr(self.lcd, "last_sent", True): self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            26 + 3 * self.STAT_CHR_W + 4,
            268,
            "/",
        )

        # bed temp area
        if not static:
            pass
        elif self.pd.bedIsHeating():
            self.lcd.draw_icon(True, self.GIF_ICON, self.icon_bed_heating_0, 6, 294)
        else:
            self.lcd.draw_icon(True, self.ICON, self.icon_bedtemp, 6, 294)

        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_yellow if self.pd.bedIsHeating() else self.color_white,
            self.color_background_black,
            3,
            26,
            300,
            self.pd.thermalManager["temp_bed"]["celsius"],
        )
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            26 + 3 * self.STAT_CHR_W + 5,
            300,
            self.pd.thermalManager["temp_bed"]["target"],
        )
        if static or getattr(self.lcd, "last_sent", True): self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            26 + 3 * self.STAT_CHR_W + 4,
            300,
            "/",
        )

        # speed area
        if static: self.lcd.draw_icon(True, self.ICON, self.icon_speed, 99, 262)
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            99 + 2 * self.STAT_CHR_W,
            268,
            self.pd.feedrate_percentage,
        )
        if static: self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            99 + 5 * self.STAT_CHR_W + 2,
            268,
            "%",
        )

        # extrude area
        if static: self.lcd.draw_icon(True, self.ICON, self.icon_MaxSpeedE, 99, 294)
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            99 + 2 * self.STAT_CHR_W,
            300,
            self.pd.extrusion_multiplier,
        )
        if static: self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            99 + 5 * self.STAT_CHR_W + 2,
            300,
            "%",
        )

        # fan speed area
        if static: self.lcd.draw_icon(True, self.ICON, self.icon_FanSpeed, 165, 262)
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            165 + 2 * self.STAT_CHR_W,
            268,
            self.pd.fan_speed,
        )
        if static: self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            165 + 5 * self.STAT_CHR_W + 2,
            268,
            "%",
        )

        # Z offset area
        if static: self.lcd.draw_icon(True, self.ICON, self.icon_z_offset, 165, 294)
        self.lcd.draw_signed_float(
            True,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            1,
            3,
            191,
            300,
            self.pd.BABY_Z_VAR * 1000,
        )


    def Draw_Title(self, title):
        self.lcd.draw_string(
            False,
            self.lcd.font_12x24,
            self.color_white,
            self.color_background_grey,
            14,
            4,
            title,
        )

    def Draw_Popup_Bkgd_105(self):
        self.lcd.draw_rectangle(
            1,
            self.color_popup_background,
            6,
            self.HEADER_HEIGHT + 6,
            self.lcd.screen_width - 6,
            self.STATUS_Y + 78,
        )

    def Draw_More_Icon(self, line):
        self.lcd.draw_icon(True, self.ICON, self.icon_more, 206, self.MBASE(line) - 14)

    def Draw_Menu_Cursor(self, line):
        self.lcd.draw_rectangle(
            1,
            self.Rectangle_color,
            0,
            self.MBASE(line) - 18,
            10,
            self.MBASE(line + 1) - 20,
        )

    def _menu_icon(self, lib, icon, x, y):
        # menu-row icons end above the row separator (MBASE + 17): tell the damage tracker,
        # so the bottom row never counts as painting over the status bar
        self.lcd.icon_damage_h = 31
        try:
            self.lcd.draw_icon(True, lib, icon, x, y)
        finally:
            self.lcd.icon_damage_h = 35

    def Draw_Menu_Icon(self, line, icon):
        self._menu_icon(self.ICON, icon, 20, self.MBASE(line) - 14)

    def Draw_Menu_Text_Icon(self, line, text_icon):
        self._menu_icon(self.selected_language, text_icon, self.LBLX, self.MBASE(line) - 16)

    def Draw_Menu_Line(self, line, icon=False, label=False):
        if label:
            self.lcd.draw_rectangle(
                1,
                self.color_background_black,
                self.LBLX,
                self.MBASE(line) - 5,
                self.lcd.screen_width,
                self.MBASE(line + 1) - 22,
            )
            self.lcd.draw_string(
                True,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                self.LBLX,
                self.MBASE(line) - 5,
                label[:max(1, (self.lcd.screen_width - self.LBLX) // self.lcd.FONT_CELL[self.lcd.font_8x8][0])],
            )
        if icon:
            self.Draw_Menu_Icon(line, icon)
        self.lcd.draw_line(
            self.color_line,
            15,
            self.MBASE(line + 1) - 22,
            235,
            self.MBASE(line + 1) - 22,
        )

    def Draw_Menu_Line_With_Only_Icons(
        self, line, icon_left=False, text_icon=False, dividing_line=True
    ):
        if icon_left:
            self.Draw_Menu_Icon(line, icon_left)
        if text_icon:
            self.lcd.draw_rectangle(
                1,
                self.color_background_black,
                self.LBLX,
                self.MBASE(line) - 5,
                self.lcd.screen_width,
                self.MBASE(line + 1) - 22,
            )
            self.Draw_Menu_Text_Icon(line, text_icon)
        if dividing_line:
            self.lcd.draw_line(
                self.color_line,
                15,
                self.MBASE(line + 1) - 22,
                235,
                self.MBASE(line + 1) - 22,
            )

    # Draw "Back" line at the top
    def Draw_Back_First(self, is_sel=True):
        self.Draw_Menu_Line_With_Only_Icons(0, self.icon_back, self.icon_TEXT_back)

        if is_sel:
            self.Draw_Menu_Cursor(0)

    def draw_move_en(self, line):
        self.lcd.move_screen_area(1, 69, 61, 102, 71, self.LBLX, line)  # "Move"

    def draw_max_en(self, line):
        self.lcd.move_screen_area(1, 245, 119, 269, 129, self.LBLX, line)  # "Max"

    def draw_max_accel_en(self, line):
        self.draw_max_en(line)
        self.lcd.move_screen_area(
            1, 1, 135, 79, 145, self.LBLX + 27, line
        )  # "Acceleration"

    def draw_speed_en(self, inset, line):
        self.lcd.move_screen_area(
            1, 184, 119, 224, 132, self.LBLX + inset, line
        )  # "Speed"

    def draw_jerk_en(self, line):
        self.lcd.move_screen_area(1, 64, 119, 106, 129, self.LBLX + 27, line)  # "Jerk"

    def draw_steps_per_mm(self, line):
        self.lcd.move_screen_area(
            1, 1, 151, 101, 161, self.LBLX, line
        )  # "Steps-per-mm"

    # Display an SD item
    def Draw_SDItem(self, item, row=0):
        fl = self.pd.GetFiles()[item]
        if len(self.pd.fl[item].split('/')) > self.pd.subdirIndex + 1:
            self.Draw_Menu_Line(row, self.icon_more, fl)
        else:
            self.Draw_Menu_Line(row, self.icon_file, fl)

    # Display a custom macro item
    def Draw_CustomMacroItem(self, item, row=0):
        macro = self.custom_macros[item]
        self.Draw_Menu_Line(row, macro["icon"], macro["label"])

    def Draw_Confirm_Cancel_Buttons(self):
        if self.select_confirm.now == 1:
            c1 = self.color_white
            c2 = self.color_popup_background
        elif self.select_cancel.now == 1:
            c1 = self.color_popup_background
            c2 = self.color_white
        else:
            c1 = self.color_popup_background
            c2 = self.color_popup_background
        self.lcd.draw_rectangle(1, c1, 28, 152, 113, 187)
        self.lcd.draw_rectangle(1, c2, 128, 152, 213, 187)
        self.lcd.draw_icon(
            True,
            self.selected_language,
            self.icon_confirm_button,
            30,
            self.HEADER_HEIGHT + 130,
        )
        self.lcd.draw_icon(
            True,
            self.selected_language,
            self.icon_cancel_button,
            130,
            self.HEADER_HEIGHT + 130,
        )

    def fl_preview_pics(self):
        n, s = self.fl_pic_id("preview_%s_normal" % self.ui_lang), self.fl_pic_id("preview_%s_sel" % self.ui_lang)
        return (n, s) if n is not None and s is not None else None

    def Draw_Print_Confirmation_Buttons(self):
        lcd = self.lcd
        pics = self.fl_preview_pics() if self.checkkey == self.print_preview else None
        if pics:
            items = []
            for i, on in enumerate((self.select_confirm.now, self.select_cancel.now == 1)):
                x0 = 4 + i * 118
                if self.rtl:
                    x0 = 240 - x0 - 114
                items.append((pics[1] if on else pics[0], x0, 286, 114, 30, (x0, 286)))
            lcd.draw_pictures(items)
            return
        for i, (label, on) in enumerate((("Print", self.select_confirm.now), ("Back", self.select_cancel.now == 1))):
            x0 = 4 + i * 118
            fill = self.FL_PRIMARY if on else self.FL_BTN
            lcd.draw_rectangle(1, fill, x0, 286, x0 + 113, 315)
            lcd.draw_string(True, lcd.font_r8x16, 0xFFFF if on else self.FL_TEXT, fill,
                            x0 + (114 - 8 * len(label)) // 2, 293, label)

    def Draw_Print_ProgressBar(self, Percentrecord=None):
        if Percentrecord is None:
            Percentrecord = self.fl_percent()
        pct = int(max(0, min(100, Percentrecord)))
        lcd = self.lcd
        big = self.FL_BIG_FONT if self.FL_BIG_FONT is not None else lcd.font_16x32
        cw = lcd.FONT_CELL[big][0]
        # right-aligned in 3 cells, "%" at a fixed spot after them: nothing overlaps, so an
        # unchanged value sends nothing (a padded "17 " under the "%" resent both every second
        # and blinked the sign)
        num = "%3d" % pct
        self.fl_text(112, 50, num, font=big)
        self.fl_text(112 + cw * 3 + 2, 50 + lcd.FONT_CELL[big][1] - 24, "% ", color=self.FL_DIM, font=lcd.font_12x24)
        w = int(223 * pct / 100)
        if getattr(self, "_rd_pbar", None) != w:
            self._rd_pbar = w
            if w > 0:
                self.fl_rect(self.FL_PRIMARY, 8, 152, 8 + w, 157)
            if w < 223:
                self.fl_rect(self.FL_HEAD, 8 + w + (1 if w else 0), 152, 231, 157)

    def _fl_sd(self):
        try:
            return self.printer.lookup_object("virtual_sdcard").get_status(self.reactor.monotonic()) or {}
        except Exception:
            return {}

    def fl_percent(self):
        # printerInterface counts only an ACTIVE file, so a paused print read 0 % (panel);
        # a paused file is still loaded (file_path set)
        sd = self._fl_sd()
        if sd.get("is_active") or sd.get("file_path"):
            return sd.get("progress", 0) * 100
        return 0

    def fl_duration(self):
        sd = self._fl_sd()
        if sd.get("is_active") or sd.get("file_path"):
            return (self.pd.job_Info or {}).get("print_duration") or 0
        return 0

    def fl_remain(self):
        """Seconds left. The slicer's estimate when the file has one (file progress alone reads
        ~1 h during warm-up: almost no bytes used yet while print_duration runs), counted from the
        first layer because the estimate leaves out heating and probing. File progress otherwise,
        and once a print overruns its estimate."""
        pct, dur = self.fl_percent(), self.fl_duration()
        by_file = dur / (pct / 100.0) - dur if pct else 0
        fname = self.pd.file_name
        info = self.rd_job.get(fname) if fname else None
        est = ((info or {}).get("meta") or {}).get("estimated_time")
        if not est:
            return by_file
        t0 = self.fl_first_layer_t(fname, dur, est)
        if t0 is None:
            return est                           # warm-up: the whole estimate is still ahead
        left = est - (dur - t0)
        return left if left > 0 else by_file

    def fl_first_layer_t(self, fname, dur, est):
        """print_duration at which the first layer started, or None while still warming up."""
        t0 = getattr(self, "_fl_t0", None)
        if t0 and t0[0] == fname and t0[1] <= dur:
            return t0[1]
        sd = self._fl_sd()
        pos, size = sd.get("file_position"), sd.get("file_size")
        ls = self.rd_layers.layers(os.path.join(self.fl_gcode_dir(), fname))
        if not ls or pos is None:
            return None
        first = ls[0][1]
        if pos < first:
            return None
        frac = (pos - first) / float(max(1, (size or 0) - first)) if size and size > first else 0
        # seen late (display restarted mid-print): back-date from the share of layers done
        t = dur if frac < 0.02 else max(0.0, dur - est * frac)
        self._fl_t0 = (fname, t)
        return t

    def Draw_Print_ProgressElapsed(self):
        if self.fl_print_pics() and self.checkkey == self.PrintProcess:
            self.fl_text(72, 160, self.rd_hm(self.fl_duration()), color=self.FL_DIM, font=self.lcd.font_r8x12, width=10)
            return
        self.fl_text(8, 160, "elapsed " + self.rd_hm(self.fl_duration()), color=self.FL_DIM,
                     font=self.lcd.font_r8x12, width=18)

    def Draw_Print_ProgressRemain(self):
        remain_time = self.fl_remain()
        txt = self.rd_hm(remain_time) if remain_time else "--"
        pics = self.fl_print_pics() and self.checkkey == self.PrintProcess
        if not pics:
            self.fl_text(112, 102, "left", color=self.FL_DIM, font=self.lcd.font_r8x12)
        self.fl_text(112, 114, txt, font=self.lcd.font_12x24, width=7)
        paused = self.pd.printingIsPaused()
        chip = (txt + " left") if remain_time and len(txt) <= 5 else (txt if remain_time else "")
        if pics:
            key = "title_paused" if paused else "title_printing"
            if getattr(self, "_fl_title", None) != (key, self.ui_lang):
                if self.fl_word(key, 0, 2, 150, 22):
                    self._fl_title = (key, self.ui_lang)
            tchip = txt if remain_time else ""
            if self.rtl:
                self.lcd.draw_string(True, self.lcd.font_r8x16, self.FL_WARN if paused else self.FL_PRIMARY,
                                     self.FL_PAGE, 8, 4, "%-10s" % tchip[:10])
            else:
                self.lcd.draw_string(True, self.lcd.font_r8x16, self.FL_WARN if paused else self.FL_PRIMARY,
                                     self.FL_PAGE, 152, 4, "%10s" % tchip[:10])
            return
        self.fl_appbar("Paused" if paused else "Printing", chip,
                       self.FL_WARN if paused else self.FL_PRIMARY)

    def Draw_Print_Preview(self):
        pics = self.fl_preview_pics() if self.checkkey == self.print_preview else None
        if pics and self.fl_can_batch():
            with self.fl_native():
                return self.Draw_Print_Preview()
        if pics:
            # page, title word and both buttons in one dip, then the live values
            self.lcd.cancel_bulk()
            self.lcd.draw_pictures([(pics[0], 0, 0, 240, 320, None)])
            self.fl_word("title_printfile", 0, 2, 150, 22)
            self.Draw_Print_Confirmation_Buttons()
            self.fl_preview_body(full=True)
            return
        self.fl_bg_card_page([(4, 117), (122, 235)])
        self.fl_appbar("Print file?", "", self.FL_DIM)
        self.fl_card(26, 278, "Preview")
        self.fl_preview_body(full=True)
        self.Draw_Print_Confirmation_Buttons()

    def Draw_Print_File_Menu(self):
        self.Clear_Title_Bar()
        # Draw "File Selection" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_file_selection,
            self.HEADER_HEIGHT,
            1,
        )
        self.Redraw_SD_List()
        self.Draw_Status_Area()

    def Draw_Prepare_Menu(self):
        self.Clear_Main_Window()
        # Draw "Prepare" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_prepare,
            self.HEADER_HEIGHT,
            1,
        )

        scroll = self.MROWS - self.index_prepare
        # self.Frame_TitleCopy(1, 178, 2, 229, 14)  # "Prepare"
        self.Draw_Back_First(self.select_prepare.now == 0)  # < Back
        if scroll + self.PREPARE_CASE_MOVE <= self.MROWS:
            self.Item_Prepare_Move(self.PREPARE_CASE_MOVE)  # Move >
        if scroll + self.PREPARE_CASE_DISA <= self.MROWS:
            self.Item_Prepare_Disable(self.PREPARE_CASE_DISA)  # Disable Stepper
        if scroll + self.PREPARE_CASE_HOME <= self.MROWS:
            self.Item_Prepare_Home(self.PREPARE_CASE_HOME)  # Auto Home
        if self.pd.HAS_ZOFFSET_ITEM:
            if scroll + self.PREPARE_CASE_ZOFF <= self.MROWS:
                self.Item_Prepare_Offset(
                    self.PREPARE_CASE_ZOFF
                )  # Edit Z-Offset / Babystep / Set Home Offset
        if self.pd.HAS_HOTEND:
            if scroll + self.PREPARE_CASE_PLA <= self.MROWS:
                self.Item_Prepare_PLA(self.PREPARE_CASE_PLA)  # Preheat PLA
            if scroll + self.PREPARE_CASE_TPU <= self.MROWS:
                self.Item_Prepare_TPU(self.PREPARE_CASE_TPU)  # Preheat TPU
        if self.pd.HAS_PREHEAT:
            if scroll + self.PREPARE_CASE_COOL <= self.MROWS:
                self.Item_Prepare_Cool(self.PREPARE_CASE_COOL)  # Cooldown
        if self.select_prepare.now:
            self.Draw_Menu_Cursor(self.select_prepare.now)
        self.Draw_Status_Area()

    def Draw_Control_Menu(self):
        self.Clear_Main_Window()
        # Draw "Control" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_control,
            self.HEADER_HEIGHT,
            1,
        )

        self.Draw_Back_First(self.select_control.now == 0)

        # self.Frame_TitleCopy(1, 128, 2, 176, 12)
        # self.lcd.move_screen_area(1, 1, 89, 83, 101, self.LBLX, self.MBASE(self.CONTROL_CASE_TEMP))  # Temperature >
        # self.lcd.move_screen_area(1, 84, 89, 128, 99, self.LBLX, self.MBASE(self.CONTROL_CASE_MOVE))  # Motion >
        # self.lcd.move_screen_area(1, 0, 104, 25, 115, self.LBLX, self.MBASE(self.CONTROL_CASE_INFO))  # Info >

        if self.select_control.now and self.select_control.now < self.MROWS:
            self.Draw_Menu_Cursor(self.select_control.now)

        # # Draw icons and lines
        self.Draw_Menu_Line_With_Only_Icons(
            1, self.icon_temperature, self.icon_TEXT_temperature
        )
        self.Draw_More_Icon(1)
        self.Draw_Menu_Line_With_Only_Icons(2, self.icon_motion, self.icon_TEXT_motion)
        self.Draw_More_Icon(2)
        self.Draw_Menu_Line_With_Only_Icons(3, self.icon_info, self.icon_TEXT_Info)
        self.Draw_More_Icon(3)
        self.Draw_Status_Area()

    def Draw_Misc_Menu(self):
        # Draw "Miscellaneous" on header
        self.lcd.draw_string_centered(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            self.MENU_CHR_W,
            self.MENU_CHR_W,
            self.lcd.screen_width / 2,
            self.HEADER_HEIGHT / 2,
            "Miscellaneous"
        )

        self.select_misc.reset()
        self.index_misc = self.MROWS
        self.Clear_Menu_Area() # Leave title bar unchanged, clear only middle of screen
        self.Draw_Back_First()

        custom_macro_count = len(self.custom_macros)
        if custom_macro_count > 0:
            if custom_macro_count > self.MROWS:
                custom_macro_count = self.MROWS
            for i in range(custom_macro_count):
                self.Draw_CustomMacroItem(i, i + 1)
        else:
            self.lcd.draw_string_centered(
                False,
                self.lcd.font_16x32,
                self.color_white,
                self.color_background_black,
                14,
                32,
                self.lcd.screen_width / 2,
                self.lcd.screen_height / 2,
                "No macros"
            )

            self.lcd.draw_string_centered(
                False,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                self.MENU_CHR_W,
                0,
                self.lcd.screen_width / 2,
                self.lcd.screen_height / 2 + 32,
                "Please follow WIKI"
            )

            self.lcd.draw_string_centered(
                False,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                self.MENU_CHR_W,
                0,
                self.lcd.screen_width / 2,
                self.lcd.screen_height / 2 + 45,
                "to include macros here"
            )

    def Draw_Info_Menu(self):
        """
        Draws the "Info" menu on the display.
        As the text stays on the bottom of each line instead of
        a normal menu item, this is manually drawn.
        """
        self.Clear_Main_Window()
        # Draw "Info" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_info,
            self.HEADER_HEIGHT,
            1,
        )

        self.Draw_Back_First()

        # Bed size 80,95,110,140,155,170,200,215,230,260
        self.lcd.draw_icon(
            True, self.selected_language, self.icon_TEXT_bed_size, self.LBLX, 75
        )
        self.lcd.draw_icon(True, self.ICON, self.icon_PrintSize, 20, 90)
        self.lcd.draw_string(
            False,
            self.lcd.font_6x12,
            self.color_white,
            self.color_background_black,
            70,
            105,
            self.pd.MACHINE_SIZE,
        )

        # Klipper version
        self.lcd.draw_icon(
            True,
            self.selected_language,
            self.icon_TEXT_hardware_version,
            self.LBLX,
            135,
        )
        self.lcd.draw_icon(True, self.ICON, self.icon_Version, 20, 140)
        self.lcd.draw_string(
            False,
            self.lcd.font_6x12,
            self.color_white,
            self.color_background_black,
            50,
            155,
            "Klipper " + self.pd.SHORT_BUILD_VERSION,
        )

        # Contact details
        self.lcd.draw_icon(
            True, self.selected_language, self.icon_TEXT_contact, self.LBLX, 185
        )
        self.lcd.draw_icon(True, self.ICON, self.icon_Contact, 20, 200)
        self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            50,
            215,
            "24bit192kHz/ender3-v3-",
        )
        self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            50,
            230,
            "se-klipper-with-display",
        )
        self.Draw_Status_Area()

    def Draw_Tune_Menu(self):
        self.Clear_Main_Window()
        # Draw "Tune" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_tune,
            self.HEADER_HEIGHT,
            1,
        )
        self.lcd.move_screen_area(1, 94, 2, 126, 12, 14, 9)
        self.lcd.move_screen_area(
            1, 1, 179, 92, 190, self.LBLX, self.MBASE(self.TUNE_CASE_SPEED)
        )  # Print speed
        if self.pd.HAS_HOTEND:
            self.lcd.move_screen_area(
                1, 197, 104, 238, 114, self.LBLX, self.MBASE(self.TUNE_CASE_TEMP)
            )  # Hotend...
            self.lcd.move_screen_area(
                1, 1, 89, 83, 101, self.LBLX + 44, self.MBASE(self.TUNE_CASE_TEMP)
            )  # Temperature
        if self.pd.HAS_HEATED_BED:
            self.lcd.move_screen_area(
                1, 240, 104, 264, 114, self.LBLX, self.MBASE(self.TUNE_CASE_BED)
            )  # Bed...
            self.lcd.move_screen_area(
                1, 1, 89, 83, 101, self.LBLX + 27, self.MBASE(self.TUNE_CASE_BED)
            )  # ...Temperature
        if self.pd.HAS_FAN:
            self.lcd.move_screen_area(
                1, 0, 119, 64, 132, self.LBLX, self.MBASE(self.TUNE_CASE_FAN)
            )  # Fan speed
        if self.pd.HAS_ZOFFSET_ITEM:
            self.lcd.move_screen_area(
                1, 93, 179, 141, 189, self.LBLX, self.MBASE(self.TUNE_CASE_ZOFF)
            )  # Z-offset
        self.Draw_Back_First(self.select_tune.now == 0)
        if self.select_tune.now:
            self.Draw_Menu_Cursor(self.select_tune.now)

        self.Draw_Menu_Line_With_Only_Icons(
            self.TUNE_CASE_SPEED, self.icon_speed, self.icon_TEXT_Printing_Speed
        )
        self.lcd.draw_int_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            200,
            self.MBASE(self.TUNE_CASE_SPEED) - 8,
            self.pd.feedrate_percentage,
        )

        if self.pd.HAS_HOTEND:
            self.Draw_Menu_Line_With_Only_Icons(
                self.TUNE_CASE_TEMP,
                self.icon_hotend_temp,
                self.icon_TEXT_nozzle_temperature,
            )
            self.lcd.draw_int_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                200,
                self.MBASE(self.TUNE_CASE_TEMP) - 8,
                self.pd.thermalManager["temp_hotend"][0]["target"],
            )

        if self.pd.HAS_HEATED_BED:
            self.Draw_Menu_Line_With_Only_Icons(
                self.TUNE_CASE_BED, self.icon_bedtemp, self.icon_TEXT_bed_temperature
            )
            self.lcd.draw_int_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                200,
                self.MBASE(self.TUNE_CASE_BED) - 8,
                self.pd.thermalManager["temp_bed"]["target"],
            )

        if self.pd.HAS_FAN:
            self.Draw_Menu_Line_With_Only_Icons(
                self.TUNE_CASE_FAN, self.icon_FanSpeed, self.icon_TEXT_fan_speed
            )
            self.lcd.draw_int_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                200,
                self.MBASE(self.TUNE_CASE_FAN) - 8,
                self.pd.thermalManager["fan_speed"][0],
            )
        if self.pd.HAS_ZOFFSET_ITEM:
            self.Draw_Menu_Line_With_Only_Icons(
                self.TUNE_CASE_ZOFF, self.icon_z_offset, self.icon_TEXT_Z_Offset
            )
            self.lcd.draw_signed_float(
                True,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                2,
                3,
                175,
                self.MBASE(self.TUNE_CASE_ZOFF) - 10,
                self.pd.BABY_Z_VAR * 100,
            )

    def Draw_Temperature_Menu(self):
        self.Clear_Main_Window()
        # Draw "Temperature" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_temperature,
            self.HEADER_HEIGHT,
            1,
        )

        self.Draw_Back_First(self.select_temp.now == 0)
        if self.select_temp.now:
            self.Draw_Menu_Cursor(self.select_temp.now)

        # Draw icons and lines
        i = 0
        if self.pd.HAS_HOTEND:
            i += 1
            # self.Draw_Menu_Line( self.TEMP_CASE_TEMP, self.icon_SetEndTemp, "Nozzle Temperature")
            self.Draw_Menu_Line_With_Only_Icons(
                self.TEMP_CASE_TEMP,
                self.icon_SetEndTemp,
                self.icon_TEXT_nozzle_temperature,
            )
            self.lcd.draw_int_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                200,
                self.MBASE(i) - 8,
                self.pd.thermalManager["temp_hotend"][0]["target"],
            )
        if self.pd.HAS_HEATED_BED:
            i += 1
            # self.Draw_Menu_Line( (self.TEMP_CASE_BED), self.icon_SetEndTemp, "Bed Temperature")
            self.Draw_Menu_Line_With_Only_Icons(
                self.TEMP_CASE_BED, self.icon_SetEndTemp, self.icon_TEXT_bed_temperature
            )
            self.lcd.draw_int_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                200,
                self.MBASE(i) - 8,
                self.pd.thermalManager["temp_bed"]["target"],
            )
        if self.pd.HAS_FAN:
            i += 1
            self.Draw_Menu_Line_With_Only_Icons(
                (self.TEMP_CASE_FAN),
                self.icon_SetEndTemp,
                self.icon_TEXT_nozzle_temperature,
            )
            self.lcd.draw_int_value(
                True,
                True,
                0,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                3,
                200,
                self.MBASE(i) - 8,
                self.pd.thermalManager["fan_speed"][0],
            )
        if self.pd.HAS_HOTEND:
            # PLA/TPU items have submenus
            i += 1
            self.Draw_Menu_Line_With_Only_Icons(
                self.TEMP_CASE_PLA,
                self.icon_SetEndTemp,
                self.icon_TEXT_preheat_pla_settings,
            )
            self.Draw_More_Icon(i)
            i += 1
            self.Draw_Menu_Line_With_Only_Icons(
                self.TEMP_CASE_TPU,
                self.icon_SetEndTemp,
                self.icon_TEXT_preheat_tpu_settings,
            )
            self.Draw_More_Icon(i)

    def Draw_Motion_Menu(self):
        self.Clear_Main_Window()
        # Draw "Motion" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_motion,
            self.HEADER_HEIGHT,
            1,
        )
        self.draw_max_en(self.MBASE(self.MOTION_CASE_RATE))
        self.draw_speed_en(27, self.MBASE(self.MOTION_CASE_RATE))  # "Max Speed"
        self.draw_max_accel_en(self.MBASE(self.MOTION_CASE_ACCEL))  # "Max Acceleration"
        self.draw_steps_per_mm(self.MBASE(self.MOTION_CASE_STEPS))  # "Steps-per-mm"

        self.Draw_Back_First(self.select_motion.now == 0)
        if self.select_motion.now:
            self.Draw_Menu_Cursor(self.select_motion.now)

        self.Draw_Menu_Line_With_Only_Icons(
            self.MOTION_CASE_RATE, self.icon_MaxSpeed, self.icon_TEXT_max_speed
        )
        self.Draw_More_Icon(self.MOTION_CASE_RATE)

        self.Draw_Menu_Line_With_Only_Icons(
            self.MOTION_CASE_ACCEL,
            self.icon_MaxAccelerated,
            self.icon_TEXT_max_acceleration,
        )
        self.Draw_More_Icon(self.MOTION_CASE_ACCEL)

        self.Draw_Menu_Line_With_Only_Icons(
            self.MOTION_CASE_STEPS, self.icon_Step, self.icon_TEXT_steps_per_mm
        )
        self.Draw_More_Icon(self.MOTION_CASE_STEPS)

    def Draw_Move_Menu(self):
        """
        Only visual: Draws the "Move" menu on the display.

        This method clears the main window and then proceeds to draw the "Move" header.
        It also draws the options for moving the X, Y, and Z axes, as well as the extruder
        option if available. It also handles drawing the menu cursor and separators.
        """
        self.Clear_Main_Window()
        self.pd.get_additional_values()
        # Draw "Move" on header
        self.lcd.draw_icon(
            False,
            self.selected_language,
            self.icon_TEXT_header_move,
            self.HEADER_HEIGHT,
            1,
        )

        self.Draw_Back_First(self.select_axis.now == 0)
        if self.select_axis.now:
            self.Draw_Menu_Cursor(self.select_axis.now)

        line_count = 1
        self.Draw_Menu_Line_With_Only_Icons(
            line_count, self.icon_move_x, self.icon_TEXT_move_x
        )
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(line_count) - 10,
            self.pd.current_position.x * self.MINUNITMULT,
        )

        line_count += 1
        self.Draw_Menu_Line_With_Only_Icons(
            line_count, self.icon_move_y, self.icon_TEXT_move_y
        )
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(line_count) - 10,
            self.pd.current_position.y * self.MINUNITMULT,
        )

        line_count += 1
        self.Draw_Menu_Line_With_Only_Icons(
            line_count, self.icon_move_z, self.icon_TEXT_move_z
        )
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(line_count) - 10,
            self.pd.current_position.z * self.MINUNITMULT,
        )

        line_count += 1
        self.Draw_Menu_Line_With_Only_Icons(
            line_count, self.icon_move_e, self.icon_TEXT_move_e
        )
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            3,
            1,
            175,
            self.MBASE(line_count) - 10,
            self.pd.current_position.e * self.MINUNITMULT,
        )

    def Draw_Manual_Probe_Menu(self, draw_static_elements=False, draw_error=False):
        if self.manual_probe == None or self.manual_probe.status["is_active"] == False:
            self.Goto_MainMenu()
            return

        PADDING = 15
        WINDOW_X = PADDING
        WINDOW_Y = self.HEADER_HEIGHT + PADDING
        WINDOW_WIDTH = self.lcd.screen_width - PADDING * 2
        line_height = self.MLINE - 10

        if draw_static_elements:
            # Draw header
            self.lcd.draw_icon(
                False,
                self.selected_language,
                self.icon_TEXT_header_leveling,
                self.HEADER_HEIGHT,
                1
            )
    
            self.lcd.draw_string(
                False,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                WINDOW_X,
                WINDOW_Y,
                "Step sizes:"
            )
            
            # Draw footer
            self.lcd.draw_string_centered(
                False,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                self.MENU_CHR_W,
                line_height,
                self.lcd.screen_width / 2.0,
                self.lcd.screen_height - line_height * 2.0,
                "Tap to toggle between steps"
            )
            
            self.lcd.draw_string_centered(
                False,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                self.MENU_CHR_W,
                line_height,
                self.lcd.screen_width / 2.0,
                self.lcd.screen_height - line_height,
                "Long press to confirm"
            )
            
        # Draw the individual steps in the selector
        step_count = len(self.MANUAL_PROBE_STEPS)
        box_margin = 5
        box_width = (WINDOW_WIDTH - (step_count - 1) * box_margin) / step_count
        line_count = 0
        for i in range(step_count):
            box_x = WINDOW_X + i * (box_width + box_margin)
            box_y = WINDOW_Y + self.MBASE(line_count) - 10
            box_bottom = WINDOW_Y + self.MBASE(line_count + 1) - 10
            box_height = box_bottom - box_y
            self.lcd.draw_rectangle(
                0,
                self.color_yellow if i == self.manual_probe_step_index else self.color_popup_background,
                box_x,
                box_y,
                box_x + box_width,
                box_bottom
            )
            
            if self.MANUAL_PROBE_STEPS[i] >= 0.1:
                # Acount for both 1.0 and 0.1 steps
                text = "%.1f" % self.MANUAL_PROBE_STEPS[i]
            else:
                # Account for 0.05 step
                text = "%.2f" % self.MANUAL_PROBE_STEPS[i]
            
            self.lcd.draw_string_centered(
                True,
                self.lcd.font_8x8,
                self.color_yellow if i == self.manual_probe_step_index else self.color_white,
                self.color_background_black,
                self.MENU_CHR_W,
                self.MENU_CHR_W,
                box_x + box_width / 2.0,
                box_y + box_height / 2.0,
                text
            )
        
        # Draw the current offset
        line_count += 2
        if not draw_static_elements:
            # No need to clear the region, as the caller will clear the whole screen
            self.lcd.draw_rectangle(
                1,
                self.color_background_black,
                WINDOW_X,
                WINDOW_Y + self.MBASE(line_count) - 10,
                WINDOW_X + WINDOW_WIDTH,
                WINDOW_Y + self.MBASE(line_count + 1) - 10
            )
        self.lcd.draw_float_value(
            True,
            True,
            0,
            self.lcd.font_8x16,
            self.color_background_red if draw_error else self.color_yellow,
            self.color_background_black,
            3,
            1,
            WINDOW_WIDTH / 2 - (5 * self.STAT_CHR_W) / 2,
            WINDOW_Y + self.MBASE(line_count) - 10,
            self.manual_probe.status["z_position"] * self.MINUNITMULT
        )

        # Draw the error message
        line_count += 1
        self.lcd.draw_rectangle(
            1,
            self.color_background_black,
            WINDOW_X,
            WINDOW_Y + self.MBASE(line_count) - 10,
            WINDOW_X + WINDOW_WIDTH,
            WINDOW_Y + self.MBASE(line_count + 1) - 10
        )
        if draw_error:
            self.lcd.draw_string_centered(
                True,
                self.lcd.font_8x8,
                self.color_background_red,
                self.color_background_black,
                self.MENU_CHR_W,
                line_height,
                self.lcd.screen_width / 2,
                WINDOW_Y + self.MBASE(line_count) - 10,
                "Out of range!"
            )

    def Draw_IconFinder(self):
        # Draw header
        self.lcd.draw_string_centered(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            self.MENU_CHR_W,
            self.MENU_CHR_W,
            self.lcd.screen_width / 2,
            self.HEADER_HEIGHT / 2,
            f"Icon finder"
        )

        self.lcd.draw_icon(
            True,
            self.ICON,
            self.select_icon_finder.now,
            self.lcd.screen_width / 2 - 16,
            self.lcd.screen_height / 2 - 16
        )

        self.lcd.draw_string_centered(
            False,
            self.lcd.font_8x8,
            self.color_yellow,
            self.color_background_black,
            self.MENU_CHR_W,
            0,
            self.lcd.screen_width / 2,
            self.lcd.screen_height - (self.MENU_CHR_W + 15) * 2,
            "Icon %i" % self.select_icon_finder.now
        )

        # Draw footer
        self.lcd.draw_string_centered(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_background_black,
            self.MENU_CHR_W,
            0,
            self.lcd.screen_width / 2,
            self.lcd.screen_height - self.MENU_CHR_W - 15,
            "Press to exit"
        )

    # ---- redesign (Fluidd look) ------------------------------------------------------------
    # Colours from Fluidd's dark theme (installed bundle) and its thermals (screenshot):
    FL_PAGE = 0x18E4     # #1E1E20 page / app bar
    FL_CARD = 0x2945     # #28282B card
    FL_HEAD = 0x3186     # #333337 card heading
    FL_BTN = 0x4A49      # #4A4A4F button
    FL_PRIMARY = 0x24BE  # #2196F3
    FL_TEXT = 0xDEDB     # #DBDBDC
    FL_DIM = 0x8C51      # #888888 secondary
    FL_NOZZLE = 0xFACB   # #FF5858
    FL_BED = 0x1E3F      # #1EC5FF
    FL_OK = 0x4D6A       # #4CAF50 success
    FL_WARN = 0xFC60     # #FB8C00 warning
    FL_ERR = 0xF22A      # #F44336 error
    FL_ITEMS = ("Print", "Prepare", "Control", "Misc", "More")
    # stock firmware only ever uses fonts up to 16x32; set lcd.font_24x48 here once the panel
    # is confirmed to have it (None = 16x32)
    FL_BIG_FONT = 6      # real 20x40 (ids 6-8 are all 20x40 on this panel; measured)
    FL_MENU_Y0 = 202
    FL_MENU_H = 23

    # small helpers ------------------------------------------------------------------------
    @staticmethod
    def rd_hm(sec):
        sec = int(sec or 0)
        h, m = sec // 3600, (sec % 3600) // 60
        return ("%dh %02dm" % (h, m)) if h else ("%dm" % m)

    def fl_text(self, x, y, txt, color=None, bg=None, font=None, width=None):
        """Opaque text; width pads with spaces so shorter values erase longer old ones.
        Right-to-left UI: the field is mirrored and the text right-aligned inside it."""
        lcd = self.lcd
        font = font if font is not None else lcd.font_r8x16
        if width:
            txt = txt[:width].rjust(width) if self.rtl else ("%-" + str(width) + "s") % txt[:width]
        if not txt:
            return
        if self.rtl:
            x = lcd.screen_width - x - lcd.FONT_CELL[font][0] * len(txt)
        lcd.draw_string(True, font, self.FL_TEXT if color is None else color,
                        self.FL_CARD if bg is None else bg, x, y, txt)

    # stored pictures (custom tjc.tft) -------------------------------------------------------
    def fl_pic_id(self, name):
        return self.fl_pics.get(name)

    def fl_rect(self, color, x0, y0, x1, y1):
        """Filled rectangle, mirrored for right-to-left pages."""
        if self.rtl:
            x0, x1 = self.lcd.screen_width - 1 - x1, self.lcd.screen_width - 1 - x0
        self.lcd.draw_rectangle(1, color, x0, y0, x1, y1)

    def fl_word(self, key, x, y, w, h):
        """Small pre-rendered word (state chip, job state) in the UI language; x is the LTR x."""
        idx = self.fl_pic_id("%s_%s" % (key, self.ui_lang))
        if idx is None:
            return False
        if self.rtl:
            x = self.lcd.screen_width - x - w
        self.lcd.draw_pictures([(idx, x, y, w, h, None)])
        return True

    FL_TITLE_KEYS = {"Objects": "title_objects", "Macros": "title_macros"}
    FL_CHIPWORD_KEYS = {"confirm?": "chip_confirm", "sent": "chip_sent"}

    def fl_list_pics(self):
        return bool(self.fl_pics) and self.checkkey in (self.ObjectsPage, self.MacrosPage) and \
            self.fl_pic_id("back_norm_%s" % self.ui_lang) is not None

    def fl_row_label(self, y, label, sel, fill, back=False, font=None):
        """List row label: stored 'Back' picture, else the text (right-aligned for Arabic)."""
        lcd = self.lcd
        if back and self.fl_list_pics():
            idx = self.fl_pic_id("back_%s_%s" % ("sel" if sel else "norm", self.ui_lang))
            lcd.draw_pictures([(idx, 4, y, 232, 20, None)])
            return
        font = font or lcd.font_r8x16
        col = 0xFFFF if sel else self.FL_TEXT
        if self.rtl:
            lcd.draw_string(True, font, col, fill, 240 - 12 - 8 * len(label), y + 2, label)
        else:
            lcd.draw_string(True, font, col, fill, 12, y + 2, label)

    def fl_set_language(self, lang, save=True):
        # "ar" is the slot of the file's second language (Arabic or any other, see custom_tft_language)
        lang = "ar" if lang in ("ar", getattr(self, "lang2_code", "ar")) else "en"
        second = lang == "ar"
        self.ui_lang, self.rtl = lang, second and getattr(self, "lang2_rtl", True)
        # stock menus: Arabic labels live in the German slots; other languages keep Creality's own
        lang2 = getattr(self, "lang2", "arabic")
        self.selected_language = self.languages[("german" if lang2 == "arabic" else lang2) if second else "english"]
        if save:
            self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_language VALUE='\"%s\"'" % lang)

    def fl_saved_language(self):
        try:
            sv = self.printer.lookup_object("save_variables")
            return sv.allVariables.get("display_language")
        except Exception:
            return None

    def fl_bg_card_page(self, buttons):
        """Backgrounds of a card page (app bar, card 26-278, button row) painted straight to
        their final colours, no full-screen clear. buttons = [(x0, x1)] drawn later."""
        lcd = self.lcd
        W, H = lcd.screen_width - 1, lcd.screen_height - 1
        lcd.cancel_bulk()
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 0, W, 25)
        lcd.draw_rectangle(1, self.FL_HEAD, 0, 26, W, 45)
        lcd.draw_rectangle(1, self.FL_CARD, 0, 46, W, 278)
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 279, W, 285)
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 316, W, H)
        x = 0
        for x0, x1 in buttons:
            if x0 > x:
                lcd.draw_rectangle(1, self.FL_PAGE, x, 286, x0 - 1, 315)
            x = x1 + 1
        if x <= W:
            lcd.draw_rectangle(1, self.FL_PAGE, x, 286, W, 315)

    # ---- latest-wins redraws -----------------------------------------------------------------
    def _lcd_busy(self):
        l = self.lcd
        return bool(getattr(l, "_txq", None)) or getattr(l, "_ack", None) is not None

    def fl_coalesce(self, key, fn):
        """Knob redraws: draw now if the link is idle, else keep only the LATEST request and draw
        it when the panel is free. Spinning faster than a full list redraw (~0.15 s) used to
        queue every step and lag up to ~1 s on the panel (30 fps)."""
        pend = self.__dict__.setdefault("_pend", {})
        pend[key] = (self.checkkey, fn)
        if not self._lcd_busy() or not hasattr(self.lcd, "_txq"):
            self._run_pend()
            return
        if getattr(self, "_pend_timer", None) is None:
            self._pend_timer = self.reactor.register_timer(self._pend_cb)
        self.reactor.update_timer(self._pend_timer, self.reactor.monotonic() + 0.01)

    def _run_pend(self):
        pend = self.__dict__.get("_pend") or {}
        items, self._pend = list(pend.values()), {}
        for ck, fn in items:
            if ck == self.checkkey:                # the page is still the one that asked
                fn()

    def _pend_cb(self, eventtime):
        if not getattr(self, "_pend", None):
            return self.reactor.NEVER
        if self._lcd_busy():
            return eventtime + 0.01
        self._run_pend()
        return self.reactor.NEVER

    def fl_can_batch(self):
        return bool(self.fl_pics) and hasattr(self.lcd, "_txq") and not isinstance(self.lcd, NativeBatch)

    @contextlib.contextmanager
    def fl_native(self):
        """Draw calls inside become one native dip (stored-picture mode only)."""
        if isinstance(self.lcd, NativeBatch) or not self.fl_pics or not hasattr(self.lcd, "_txq"):
            yield
            return
        real = self.lcd
        batch = NativeBatch(real)
        self.lcd = batch
        try:
            yield
        finally:
            self.lcd = real
            if batch.items:
                real.draw_pictures(batch.items)

    def fl_clear(self):
        """Full-screen page fill (stock code never uses the 0x52 clear command) and drop any
        half-sent thumbnail from the previous page."""
        self.lcd.cancel_bulk()
        self._fl_title = self._fl_chipw = self._fl_hdr = None     # stored words: redraw on this page
        self.lcd.draw_rectangle(1, self.FL_PAGE, 0, 0, self.lcd.screen_width - 1, self.lcd.screen_height - 1)

    def fl_card(self, y0, y1, title, right=""):
        lcd = self.lcd
        # heading and body side by side: every pixel painted once, straight to its colour
        lcd.draw_rectangle(1, self.FL_HEAD, 0, y0, lcd.screen_width - 1, y0 + 19)
        lcd.draw_rectangle(1, self.FL_CARD, 0, y0 + 20, lcd.screen_width - 1, y1)
        lcd.draw_string(True, lcd.font_r8x16, self.FL_TEXT, self.FL_HEAD, 8, y0 + 2, title)
        if right:
            lcd.draw_string(True, lcd.font_r8x12, self.FL_DIM, self.FL_HEAD, 232 - 8 * len(right), y0 + 4, right)

    def fl_appbar(self, title, chip, chip_color, chip_key=None):
        lcd = self.lcd
        if self.fl_list_pics() and title in self.FL_TITLE_KEYS:
            tk = self.FL_TITLE_KEYS[title]
            if getattr(self, "_fl_title", None) != (tk, self.ui_lang):
                if self.fl_word(tk, 0, 2, 150, 22):
                    self._fl_title = (tk, self.ui_lang)
            ck = self.FL_CHIPWORD_KEYS.get(chip)
            if ck:
                if getattr(self, "_fl_chipw", None) != (ck, self.ui_lang):
                    self.fl_word(ck, 152, 2, 80, 22)
                    self._fl_chipw = (ck, self.ui_lang)
                return
            self._fl_chipw = None
            txt = chip.split(" ")[0] if self.ui_lang != "en" else chip   # other languages: the number only
            if self.rtl:
                lcd.draw_string(True, lcd.font_r8x16, chip_color, self.FL_PAGE, 8, 4, "%-10s" % txt[:10])
            else:
                lcd.draw_string(True, lcd.font_r8x16, chip_color, self.FL_PAGE, 152, 4, "%10s" % txt[:10])
            return
        if self.checkkey == self.MainMenu and self.fl_pics and chip_key:
            # title is part of the stored page; the chip is a stored word in the UI language
            if getattr(self, "_fl_chip", None) != (chip_key, self.ui_lang):
                if self.fl_word(chip_key, 152, 2, 80, 22):
                    self._fl_chip = (chip_key, self.ui_lang)
                    return
            else:
                return
        lcd.draw_string(True, lcd.font_r8x16, self.FL_TEXT, self.FL_PAGE, 8, 4, "%-18s" % title[:18])
        lcd.draw_string(True, lcd.font_r8x16, chip_color, self.FL_PAGE, 232 - 8 * 10, 4, "%10s" % chip[:10])

    def fl_heaters(self):
        et = self.reactor.monotonic()
        out = []
        for name, obj, col in (("Nozzle", "extruder", self.FL_NOZZLE), ("Bed", "heater_bed", self.FL_BED)):
            try:
                st = self.printer.lookup_object(obj).get_status(et)
            except Exception:
                st = {}
            out.append((name, col, float(st.get("temperature", 0.0)), float(st.get("target", 0.0)),
                        float(st.get("power", 0.0))))
        return out

    def fl_state(self):
        js = (self.pd.job_Info or {}).get("state")
        if js == "printing":
            return "Printing", self.FL_PRIMARY
        if js == "paused":
            return "Paused", self.FL_WARN
        hs = self.fl_heaters()
        if all(t <= 0 for _, _, _, t, _ in hs):
            return "Idle", self.FL_DIM
        if all(t <= 0 or abs(c - t) <= 2 for _, _, c, t, _ in hs):
            return "Ready", self.FL_OK
        return "Heating", self.FL_WARN

    FL_CHIP_KEYS = {"Idle": "chip_idle", "Ready": "chip_ready", "Heating": "chip_heating",
                    "Printing": "chip_printing", "Paused": "chip_paused"}

    def fl_heater_rows(self, y0, row_h, full, big=True):
        """Fluidd thermals table: colour mark, name, power, actual / target, power bar."""
        lcd = self.lcd
        for i, (name, col, cur, tgt, pwr) in enumerate(self.fl_heaters()):
            y = y0 + i * row_h
            baked = self.fl_pics and (self.checkkey == self.MainMenu or
                                      (self.checkkey == self.PrintProcess and self.fl_print_pics()) or
                                      (self.checkkey == self.print_preview and self.fl_preview_pics()))
            if full and not baked:
                self.fl_rect(col, 6, y + 2, 9, y + 17)
                self.fl_text(16, y + 2, name)
            off = "off" if self.ui_lang == "en" else "-"     # the panel font has no non-Latin letters
            self.fl_text(82, y + 4, ("%d%%" % round(pwr * 100)) if tgt > 0 else off,
                         color=self.FL_DIM, font=lcd.font_r8x12, width=4)
            if big:
                self.fl_text(120, y - 2, "%3d" % round(cur), font=lcd.font_12x24)
            else:
                self.fl_text(132, y + 2, "%3d" % round(cur))
            self.fl_text(160, y + 2, ("/%d" % round(tgt)) if tgt > 0 else "/" + off, color=self.FL_DIM, width=5)
            w = int(224 * max(0.0, min(1.0, pwr))) if tgt > 0 else 0
            key = "_fl_pbar_%d" % y
            if full or getattr(self, key, None) != w:
                setattr(self, key, w)
                if w > 0:
                    self.fl_rect(col, 6, y + 22, 6 + w, y + 23)
                if w < 224:
                    self.fl_rect(self.FL_HEAD, 6 + w + (1 if w else 0), y + 22, 230, y + 23)

    @staticmethod
    def fl_pick_thumb(info, size_px, max_rects):
        """Finest thumbnail resolution that divides size_px and stays within max_rects."""
        ths = (info or {}).get("thumbs") or {}
        fits = [n for n in sorted(ths, reverse=True) if size_px % n == 0]
        for n in fits:
            if len(ths[n][2]) <= max_rects:
                return ths[n]
        if fits:
            return ths[fits[-1]]
        return (info or {}).get("thumb")

    def fl_thumb(self, x, y, scale, filename, size_px):
        """Draw the file's thumbnail (or a placeholder box until it is ready)."""
        lcd = self.lcd
        info = self.rd_job.get(filename) if filename else None
        if info is None and filename:
            info = self.rd_job.cache.get(filename)   # may have completed synchronously
        # link budget: ~14 B per rectangle at 4 KB/s -> 48 px slot ~0.3 s, 96 px slot ~0.5 s
        th = self.fl_pick_thumb(info, size_px, 90 if size_px <= 48 else 140) if info else None
        if not th:
            lcd.draw_rectangle(1, self.FL_HEAD, x, y, x + size_px - 1, y + size_px - 1)
            return False
        n, cols, rects = th
        lcd.cancel_bulk()       # one thumbnail at a time: never let an older one paint over this
        s = max(1, size_px // n)
        real = lcd._lcd if isinstance(lcd, NativeBatch) else lcd
        if self.fl_pics and hasattr(real, "_txq") and hasattr(real, "native_bulk"):
            # picture mode: the thumbnail as low-priority NATIVE fills after the page
            items = [("fill", x, y, n * s, n * s, cols[0])]
            for ci, gx0, gy0, gx1, gy1 in rects:
                items.append(("fill", x + gx0 * s, y + gy0 * s, (gx1 - gx0 + 1) * s, (gy1 - gy0 + 1) * s, cols[ci]))
            real.native_bulk(items)
            return True
        lcd.draw_rectangle(1, cols[0], x, y, x + n * s - 1, y + n * s - 1)
        by_col = {}
        for ci, gx0, gy0, gx1, gy1 in rects:
            by_col.setdefault(ci, []).append((x + gx0 * s, y + gy0 * s, x + (gx1 + 1) * s - 1, y + (gy1 + 1) * s - 1))
        for ci in sorted(by_col):
            lcd.fill_rects(cols[ci], by_col[ci], bulk=True)
        return True

    def fl_gcode_dir(self):
        try:
            return self.printer.lookup_object("virtual_sdcard").sdcard_dirname
        except Exception:
            return os.path.expanduser("~/printer_data/gcodes")

    def fl_job_ready(self, filename):
        """Job metadata / thumbnail arrived (reactor thread): fill in whatever shows it."""
        if self.checkkey == self.MainMenu:
            self.fl_home_job(full=True)
        elif self.checkkey == self.PrintProcess and filename == self.pd.file_name:
            self.fl_thumb(8, 50, 2, filename, 96)
        elif self.checkkey == self.print_preview and filename == self.pd.selectedFile:
            self.fl_preview_body(full=True)

    # home ---------------------------------------------------------------------------------
    def rd_menu_move(self, old, new):
        """Selection move: both bar rectangles back to back (one link window), then labels."""
        lcd = self.lcd
        n, s = self.fl_pic_id("home_%s_normal" % self.ui_lang), self.fl_pic_id("home_%s_sel" % self.ui_lang)
        if n is not None and s is not None:
            # stored pages: old row from the normal page, new row from the selected page (one dip)
            items = []
            for i, idx in ((old, n), (new, s)):
                y = self.FL_MENU_Y0 + i * self.FL_MENU_H
                items.append((idx, 0, y, 240, self.FL_MENU_H - 2, (0, y)))
            lcd.draw_pictures(items)
            return
        rows = ((old, False), (new, True))
        for i, sel in rows:
            y = self.FL_MENU_Y0 + i * self.FL_MENU_H
            lcd.draw_rectangle(1, self.FL_PRIMARY if sel else self.FL_PAGE, 4, y, 235, y + self.FL_MENU_H - 3)
        for i, sel in rows:
            y = self.FL_MENU_Y0 + i * self.FL_MENU_H
            lcd.draw_string(True, lcd.font_r8x16, 0xFFFF if sel else self.FL_TEXT,
                            self.FL_PRIMARY if sel else self.FL_PAGE, 16, y + 3, self.FL_ITEMS[i])

    def rd_menu_row(self, i, selected):
        lcd = self.lcd
        y = self.FL_MENU_Y0 + i * self.FL_MENU_H
        fill = self.FL_PRIMARY if selected else self.FL_PAGE
        lcd.draw_rectangle(1, fill, 4, y, 235, y + self.FL_MENU_H - 3)
        lcd.draw_string(True, lcd.font_r8x16, 0xFFFF if selected else self.FL_TEXT, fill, 16, y + 3, self.FL_ITEMS[i])

    def fl_home_job(self, full=False):
        """Job card: current/last file thumbnail, name, result."""
        ps = self.pd.job_Info or {}
        fname = ps.get("filename") or ""
        state = ps.get("state") or ""
        last = self.rd_job.last_job if not fname else None
        if not fname and last:
            fname = last.get("filename") or ""
            state = last.get("status") or ""
        key = (fname, state, bool(self.rd_job.cache.get(fname, {}).get("thumb")))
        if not full and getattr(self, "_fl_job_key", None) == key:
            return
        self._fl_job_key = key
        lcd = self.lcd
        pics = bool(self.fl_pics) and self.checkkey == self.MainMenu
        fresh = pics and getattr(self, "_fl_page_fresh", False) and getattr(self, "_fl_jobwords", None) == (
            fname, state, self.ui_lang, bool(ps.get("filename")))
        if pics and not fresh:
            self.fl_rect(self.FL_HEAD, 0, 112, 239, 131); self.fl_rect(self.FL_CARD, 0, 132, 239, 196)
            self.fl_word("jobt_job" if ps.get("filename") else "jobt_last", 0, 112, 120, 20)
        elif not pics:
            self.fl_card(112, 196, "Job" if ps.get("filename") else "Last job")
        if not fname:
            if not (pics and (fresh or self.fl_word("js_none", 8, 150, 200, 16))):
                self.fl_text(8, 150, "No print yet", color=self.FL_DIM)
            return
        self.fl_thumb(184 if self.rtl else 8, 138, 1, fname, 48)
        base = fname.split("/")[-1]
        self.fl_text(64, 138, base[:21], font=lcd.font_r8x12, width=21)
        self.fl_text(64, 152, base[21:42], font=lcd.font_r8x12, width=21)
        res = {"complete": ("Completed", self.FL_OK), "completed": ("Completed", self.FL_OK),
               "cancelled": ("Cancelled", self.FL_ERR), "error": ("Error", self.FL_ERR),
               "klippy_shutdown": ("Interrupted", self.FL_ERR), "printing": ("Printing", self.FL_PRIMARY),
               "paused": ("Paused", self.FL_WARN)}.get(state, ("Ready to print", self.FL_DIM))
        wkey = {"Completed": "js_completed", "Cancelled": "js_cancelled", "Error": "js_error",
                "Interrupted": "js_interrupted", "Printing": "js_printing", "Paused": "js_paused",
                "Ready to print": "js_ready"}[res[0]]
        if not (pics and (fresh or self.fl_word(wkey, 64, 170, 128, 16))):
            self.fl_text(64, 170, res[0], color=res[1], width=16)
        dur = (last or {}).get("print_duration") if last else ps.get("print_duration")
        if dur:
            self.fl_text(64, 184, self.rd_hm(dur), color=self.FL_DIM, font=lcd.font_r8x12, width=12)

    def fl_job_state(self):
        ps = self.pd.job_Info or {}
        fname = ps.get("filename") or ""
        state = ps.get("state") or ""
        last = self.rd_job.last_job if not fname else None
        if not fname and last:
            fname = last.get("filename") or ""
            state = last.get("status") or ""
        res = {"complete": "js_completed", "completed": "js_completed", "cancelled": "js_cancelled",
               "error": "js_error", "klippy_shutdown": "js_interrupted", "printing": "js_printing",
               "paused": "js_paused"}.get(state, "js_ready")
        return ps, fname, state, last, ("js_none" if not fname else res)

    def fl_home_words(self):
        """Stored words of the home page (state chip, job title, job state) right after the page
        picture, so they merge into its dip: no mode switch between binary frames."""
        st, _ = self.fl_state()
        ck = self.FL_CHIP_KEYS.get(st)
        if ck and self.fl_word(ck, 152, 2, 80, 22):
            self._fl_chip = (ck, self.ui_lang)
        ps, fname, state, last, wkey = self.fl_job_state()
        self.fl_word("jobt_job" if ps.get("filename") else "jobt_last", 0, 112, 120, 20)
        if wkey == "js_none":
            self.fl_word(wkey, 8, 150, 200, 16)
        else:
            self.fl_word(wkey, 64, 170, 128, 16)
        self._fl_jobwords = (fname, state, self.ui_lang, ps.get("filename") is not None and bool(ps.get("filename")))

    def fl_aux_temps(self):
        """MCU / host temperature sensors, as in Fluidd's thermals card."""
        et, out = self.reactor.monotonic(), []
        # MCU and CPU (the host's CPU sensor): acronyms that read the same in every UI language
        for label, name in (("MCU", "temperature_sensor mcu_temp"), ("CPU", "temperature_sensor raspberry_pi")):
            try:
                t = self.printer.lookup_object(name).get_status(et).get("temperature")
            except Exception:
                t = None
            if t is not None:
                out.append("%s %d" % (label, round(t)))
        return "  ".join(out)

    def Draw_Main_Status(self, full=False):
        """Home live part: app bar chip, thermals, job card."""
        st, col = self.fl_state()
        if full and not getattr(self, "_fl_page_fresh", False):
            self._fl_chip = None
        self.fl_appbar("Ender 3 V3 SE", st, col, chip_key=self.FL_CHIP_KEYS.get(st))
        aux = self.fl_aux_temps()
        if aux or full:
            if self.rtl:
                self.lcd.draw_string(True, self.lcd.font_r8x12, self.FL_DIM, self.FL_HEAD, 8, 30, "%-16s" % aux[:16])
            else:
                self.lcd.draw_string(True, self.lcd.font_r8x12, self.FL_DIM, self.FL_HEAD, 104, 30, "%16s" % aux[:16])
        self.fl_heater_rows(48, 30, full)
        self.fl_home_job(full)


    # objects page (exclude parts) + current-layer G-code preview ---------------------------
    MAP_X0, MAP_Y0, MAP_PX = 40, 48, 160          # bed map square on screen
    OBJ_ROWS, OBJ_ROW_H, OBJ_Y0 = 4, 22, 222

    def fl_bed(self):
        try:
            mx = self.printer.lookup_object("toolhead").get_status(self.reactor.monotonic())["axis_maximum"]
            return (float(mx[0]) or 220.0, float(mx[1]) or 220.0)
        except Exception:
            return (220.0, 220.0)

    def fl_objects(self):
        try:
            st = self.printer.lookup_object("exclude_object").get_status(self.reactor.monotonic())
        except Exception:
            st = {}
        return (list(st.get("objects") or []), list(st.get("excluded_objects") or []), st.get("current_object"))

    @staticmethod
    def fl_obj_label(name):
        m = re.match(r"(.*?)(?:_id_\d+)?(?:_copy_(\d+))?$", name or "", re.I)
        base = ((m.group(1) if m else name) or name).replace("_", " ")
        base = base[:1].upper() + base[1:].lower()      # Klipper upper-cases names: BODY7 -> Body7
        cp = m.group(2) if m else None
        return (base + (" #%d" % (int(cp) + 1) if cp and cp != "0" else ""))[:22]

    @classmethod
    def fl_obj_labels(cls, names, width=18):
        """Row labels that tell parts apart in `width` chars: slicer names often share a long
        prefix (Puzzle_part_12_rep_STL_26_id_..), which truncation would leave identical."""
        full = []
        for n in names:
            m = re.match(r"(.*?)(?:_id_\d+)?(?:_copy_(\d+))?$", n or "", re.I)
            base = ((m.group(1) if m else n) or n or "").replace("_", " ").split()
            cp = m.group(2) if m else None
            full.append((base, cp))
        k = 0
        if len(full) > 1:
            while all(len(b) > k + 1 for b, _ in full) and len({b[k].lower() for b, _ in full}) == 1:
                k += 1
            if k and all(b[k].isdigit() for b, _ in full):
                k -= 1                       # keep the word before a bare number: "...Stl 26"
        out = []
        for b, cp in full:
            words = b[k:] if k and len(" ".join(b)) > width else b
            t = " ".join(words)
            t = t[:1].upper() + t[1:].lower()
            if k and words is not b:
                t = "..." + t
            out.append(t + (" #%d" % (int(cp) + 1) if cp and cp != "0" else ""))
        seen = {}
        for i, t in enumerate(out):
            seen.setdefault(t[:width], []).append(i)
        for t, idx in seen.items():
            if len(idx) > 1:
                for j, i in enumerate(idx):
                    tag = " #%d" % (j + 1)
                    out[i] = out[i][:width - len(tag)].rstrip() + tag
        return [t[:width] for t in out]

    def fl_map_xy(self, x, y):
        bw, bh = self.fl_bed()
        return (self.MAP_X0 + int(x / bw * (self.MAP_PX - 1)), self.MAP_Y0 + self.MAP_PX - 1 - int(y / bh * (self.MAP_PX - 1)))

    def fl_obj_outlines(self, only=None):
        lcd = self.lcd
        objs, excl, cur = self.fl_objects()
        sel = self.obj_sel - 1
        boxes = []
        for i, o in enumerate(objs):
            poly = o.get("polygon") or []
            if not poly:
                continue
            xs = [pt[0] for pt in poly]; ys = [pt[1] for pt in poly]
            x0, y1 = self.fl_map_xy(min(xs), min(ys)); x1, y0 = self.fl_map_xy(max(xs), max(ys))
            if only is None or o.get("name") in only or i == sel:
                boxes.append((i, o.get("name"), x0, y0, x1, y1))
        # rings first (erase old selection), the selected ring last so neighbours cannot cut it
        for i, name, x0, y0, x1, y1 in boxes:
            if i != sel:
                lcd.draw_rectangle(0, self.FL_PAGE, x0 - 2, y0 - 2, x1 + 2, y1 + 2)
        for i, name, x0, y0, x1, y1 in boxes:
            col = self.FL_ERR if name in excl else (self.FL_PRIMARY if name == cur else self.FL_DIM)
            lcd.draw_rectangle(0, col, x0, y0, x1, y1)
            if name in excl:
                lcd.draw_line(self.FL_ERR, x0, y0, x1, y1)
                lcd.draw_line(self.FL_ERR, x0, y1, x1, y0)
        for i, name, x0, y0, x1, y1 in boxes:
            if i == sel:
                lcd.draw_rectangle(0, 0xFFFF, x0 - 2, y0 - 2, x1 + 2, y1 + 2)

    def fl_cur_layer(self):
        """(layer index 0-based or None, total or None) for the running file.
        Order: reader byte position in the layer index (exact), slicer's SET_PRINT_STATS_INFO,
        then live Z (can jump ahead on Z-hops, so last)."""
        if not self.pd.file_name:
            return None, None
        path = os.path.join(self.fl_gcode_dir(), self.pd.file_name or "")
        ls = self.rd_layers.layers(path)
        info = (self.pd.job_Info or {}).get("info") or {}
        total = len(ls) if ls else info.get("total_layer")
        et = self.reactor.monotonic()
        try:
            pos = self.printer.lookup_object("virtual_sdcard").get_status(et).get("file_position")
        except Exception:
            pos = None
        if ls and pos:
            return self.rd_layers.layer_for_pos(path, pos), total
        if info.get("current_layer"):
            return int(info["current_layer"]) - 1, total
        try:
            z = self.printer.lookup_object("gcode_move").get_status(et)["gcode_position"][2]
        except Exception:
            z = None
        return (self.rd_layers.layer_for_z(path, z) if (ls and z is not None) else None), total

    fl_obj_layer = fl_cur_layer

    def fl_obj_map(self, full=False):
        lcd = self.lcd
        layer, total = self.fl_obj_layer()
        path = os.path.join(self.fl_gcode_dir(), self.pd.file_name or "")
        rects = self.rd_layers.get(path, layer, self.fl_bed()) if layer is not None else None
        key = (layer, rects is not None, total)
        if not full and key == getattr(self, "_obj_map_key", None):
            return
        self._obj_map_key = key
        if self.fl_list_pics():
            if getattr(self, "_fl_hdr", None) != self.ui_lang:
                self.fl_word("hdr_layer", 0, 26, 90, 20)
                self._fl_hdr = self.ui_lang
            self.fl_text(96, 28, ("%d/%s" % (layer + 1, total or "?")) if layer is not None else "...",
                         bg=self.FL_HEAD, width=9)
        else:
            self.fl_text(8, 28, ("Layer %d/%s" % (layer + 1, total or "?")) if layer is not None else "Layer ...",
                         bg=self.FL_HEAD, width=14)
        lcd.cancel_bulk()
        lcd.draw_rectangle(1, self.FL_PAGE, self.MAP_X0 - 3, self.MAP_Y0 - 3,
                           self.MAP_X0 + self.MAP_PX + 2, self.MAP_Y0 + self.MAP_PX + 2)
        self._obj_noz = None                     # the frame repaint erased the nozzle ticks
        if rects:
            n = self.rd_layers.cells
            s = self.MAP_PX // n
            boxes = [(self.MAP_X0 + gx0 * s, self.MAP_Y0 + gy0 * s, self.MAP_X0 + (gx1 + 1) * s - 1,
                      self.MAP_Y0 + (gy1 + 1) * s - 1) for _, gx0, gy0, gx1, gy1 in rects]
            lcd.bulk_done_cb = self.fl_obj_outlines_if_here
            lcd.fill_rects(self.FL_BTN, boxes, bulk=True)
        self.fl_obj_outlines()

    def fl_obj_outlines_if_here(self):
        if self.checkkey == self.ObjectsPage:
            self.fl_obj_outlines()

    def fl_obj_list(self, rows=None):
        """rows: item indices to repaint (None = all visible); a scroll repaints all."""
        if self.fl_list_pics() and self.fl_can_batch():
            with self.fl_native():
                return self.fl_obj_list(rows)
        lcd = self.lcd
        objs, excl, cur = self.fl_objects()
        top0 = self.obj_top
        _names = [o.get("name") for o in objs]
        items = [("Back", None)] + list(zip(self.fl_obj_labels(_names), _names))
        self.obj_sel = max(0, min(self.obj_sel, len(items) - 1))
        if self.obj_sel < self.obj_top:
            self.obj_top = self.obj_sel
        if self.obj_sel >= self.obj_top + self.OBJ_ROWS:
            self.obj_top = self.obj_sel - self.OBJ_ROWS + 1
        if top0 != self.obj_top:
            rows = None
        texts = []
        for r in range(self.OBJ_ROWS):
            i = self.obj_top + r
            if rows is not None and i not in rows:
                continue
            y = self.OBJ_Y0 + r * self.OBJ_ROW_H
            sel = i == self.obj_sel
            fill = self.FL_PRIMARY if sel else self.FL_PAGE
            if i >= len(items):
                lcd.draw_rectangle(1, self.FL_PAGE, 4, y, 235, y + self.OBJ_ROW_H - 3)
                continue
            label, name = items[i]
            state = ""
            col = 0xFFFF if sel else self.FL_TEXT
            if name in excl:
                state, col = "excluded", (0xFFFF if sel else self.FL_DIM)
            elif name and name == cur:
                state = "printing"
            if not (i == 0 and self.fl_list_pics()):
                lcd.draw_rectangle(1, fill, 4, y, 235, y + self.OBJ_ROW_H - 3)
            texts.append((col, fill, y, label[:18], sel, state, i == 0))
        # rectangles first (bar swap in one link window), then labels on the cleared rows
        pics = self.fl_list_pics()
        for col, fill, y, label, sel, state, back in texts:
            if back and pics:
                self.fl_row_label(y, label, sel, fill, back=True)
                continue
            if self.rtl:
                lcd.draw_string(True, lcd.font_r8x16, col, fill, 240 - 12 - 8 * len(label), y + 2, label)
            else:
                lcd.draw_string(True, lcd.font_r8x16, col, fill, 12, y + 2, label)
            if state:
                sk = "st_%s_%s_%s" % (state, "sel" if sel else "norm", self.ui_lang)
                idx = self.fl_pic_id(sk) if pics else None
                sx = 8 if self.rtl else 168
                if idx is not None:
                    lcd.draw_pictures([(idx, sx, y + 3, 64, 16, None)])
                else:
                    lcd.draw_string(True, lcd.font_r8x12, 0xFFFF if sel else self.FL_DIM, fill,
                                    (8 if self.rtl else 232 - 8 * len(state)), y + 5, state)
        n_left = len([o for o in objs if o.get("name") not in excl])
        armed = getattr(self, "_obj_armed", None)
        if armed and time.time() - armed[1] < 6:
            self.fl_appbar("Objects", "confirm?", self.FL_WARN)
        else:
            self.fl_appbar("Objects", "%d left" % n_left, self.FL_PRIMARY)

    def Goto_Objects(self):
        if self.fl_can_batch():
            self.checkkey = self.ObjectsPage
            with self.fl_native():
                return self.Goto_Objects()
        self.checkkey = self.ObjectsPage
        self.obj_sel, self.obj_top, self._obj_armed = 0, 0, None
        self._obj_state_key = None
        self.fl_clear()
        if self.fl_list_pics():
            self.fl_appbar("Objects", "", self.FL_PRIMARY)
        self.fl_card(26, 212, "" if self.fl_list_pics() else "Layer")
        self.fl_obj_map(full=True)
        self.fl_obj_list()

    def fl_obj_tick(self):
        """1 s update: current object / exclusions / layer changed -> redraw what changed."""
        objs, excl, cur = self.fl_objects()
        prev = getattr(self, "_obj_state_key", None)
        if prev is None or prev[0] != tuple(excl):
            self.fl_obj_outlines()
            self.fl_obj_list()
        elif prev[1] != cur:
            self.fl_obj_outlines(only=(prev[1], cur))   # just the two outlines that changed
            names = [o.get("name") for o in objs]
            self.fl_obj_list(rows={names.index(x) + 1 for x in (prev[1], cur) if x in names})
        self._obj_state_key = (tuple(excl), cur)
        self.fl_obj_map()
        self.fl_obj_nozzle()
        armed = getattr(self, "_obj_armed", None)
        if armed and time.time() - armed[1] >= 6:
            self._obj_armed = None
            self.fl_obj_list()

    def fl_obj_nozzle(self):
        """Live nozzle position as two orange ticks in the map's frame (under X, beside Y):
        a few bytes per second, never drawn over the layer picture."""
        try:
            st = self.printer.lookup_object("motion_report").get_status(self.reactor.monotonic())
            pos = st.get("live_position")
        except Exception:
            pos = None
        if not pos:
            try:
                pos = self.printer.lookup_object("toolhead").get_status(self.reactor.monotonic()).get("position")
            except Exception:
                pos = None
        if not pos:
            return
        bw, bh = self.fl_bed()
        x = max(0.0, min(bw, float(pos[0]))); y = max(0.0, min(bh, float(pos[1])))
        sx, sy = self.fl_map_xy(x, y)
        new = (sx, sy)
        old = getattr(self, "_obj_noz", None)
        if old == new:
            return
        lcd = self.lcd
        bot = self.MAP_Y0 + self.MAP_PX                  # 3 px frame strip below the map
        left = self.MAP_X0 - 3                           # 3 px frame strip left of the map
        if old is not None:
            lcd.draw_rectangle(1, self.FL_PAGE, old[0] - 3, bot, old[0] + 3, bot + 2)
            lcd.draw_rectangle(1, self.FL_PAGE, left, old[1] - 3, left + 2, old[1] + 3)
        lcd.draw_rectangle(1, self.FL_WARN, sx - 3, bot, sx + 3, bot + 2)
        lcd.draw_rectangle(1, self.FL_WARN, left, sy - 3, left + 2, sy + 3)
        self._obj_noz = new

    def HMI_Objects(self):
        enc = self.get_encoder_state()
        if enc == self.ENCODER_DIFF_NO:
            return
        objs, excl, cur = self.fl_objects()
        n = len(objs) + 1
        old = self.obj_sel
        if enc in (self.ENCODER_DIFF_CW, self.ENCODER_DIFF_FAST_CW) and self.obj_sel < n - 1:
            self.obj_sel += 1
        elif enc in (self.ENCODER_DIFF_CCW, self.ENCODER_DIFF_FAST_CCW) and self.obj_sel > 0:
            self.obj_sel -= 1
        if self.obj_sel != old:
            self._obj_armed = None
            names = [objs[k - 1].get("name") for k in (old, self.obj_sel) if k > 0]
            self.fl_obj_outlines(only=tuple(names))
            self.fl_obj_list(rows={old, self.obj_sel})
            return
        elif enc == self.ENCODER_DIFF_ENTER:
            if self.obj_sel == 0:
                self.Goto_PrintProcess()
                return
            name = objs[self.obj_sel - 1].get("name")
            if name in excl:
                return
            armed = getattr(self, "_obj_armed", None)
            if armed and armed[0] == name and time.time() - armed[1] < 6:
                self._obj_armed = None
                self.fl_run_gcode("EXCLUDE_OBJECT NAME=%s" % name)
            else:
                self._obj_armed = (name, time.time())
            self.fl_obj_list(rows={self.obj_sel})

    def rd_print_buttons(self):
        self.show_tune()
        if self.pd.printingIsPaused():
            self.show_continue()
        else:
            self.show_pause()
        self.show_stop()
        self.show_parts()

    def show_parts(self):
        self.rd_print_button(3, "Parts", self.select_print.now == 3)

    def fl_layers_ready(self):
        if self.checkkey == self.ObjectsPage:
            self.fl_obj_map()


    # macros page (Fluidd: every gcode_macro not starting with "_") -------------------------
    MAC_Y0, MAC_H, MAC_ROWS = 30, 22, 13

    def fl_run_gcode(self, cmd):
        """Run G-code like Fluidd does: from a reactor callback, under the G-code mutex
        (run_script), errors reported to the console instead of escaping into the reactor."""
        def run(eventtime=None):
            try:
                self.gcode.run_script(cmd)
            except Exception as e:
                logging.warning("display: %s failed: %s", cmd, e)
                try:
                    self.gcode.respond_info("Display: %s failed: %s" % (cmd, e))
                except Exception:
                    pass
        if hasattr(self.reactor, "register_callback"):
            self.reactor.register_callback(run)
        else:
            run()

    def cmd_DISPLAY_TX(self, gcmd):
        self.lcd.TX_BUDGET = gcmd.get_int("BUDGET", self.lcd.TX_BUDGET, minval=8, maxval=180)
        self.lcd.TX_PERIOD = gcmd.get_float("PERIOD", self.lcd.TX_PERIOD, minval=0.002, maxval=0.2)
        self.lcd.PIC_HOLD_FULL = gcmd.get_float("HOLD", self.lcd.PIC_HOLD_FULL, minval=0.0, maxval=1.0)
        self.lcd.PIC_HOLD_BASE = gcmd.get_float("HOLDBASE", self.lcd.PIC_HOLD_BASE, minval=0.0, maxval=1.0)
        self.lcd.PIC_HOLD_PRE = gcmd.get_float("HOLDPRE", self.lcd.PIC_HOLD_PRE, minval=0.0, maxval=1.0)
        gcmd.respond_info("display tx: %d bytes / %.3f s; pic hold %.0f ms + %.0f ms/full screen; last key->first bytes %.1f ms" % (
            self.lcd.TX_BUDGET, self.lcd.TX_PERIOD, 1000 * self.lcd.PIC_HOLD_BASE, 1000 * self.lcd.PIC_HOLD_FULL,
            1000 * (getattr(self.lcd, "lat_last", None) or 0)))
        lcd = self.lcd
        gcmd.respond_info("queue: %d B txq, barriers %s, bulk groups %d, next_ok in %.3f s" % (
            len(lcd._txq), lcd._tx_barriers, len(lcd._bulk), lcd._tx_next_ok - self.reactor.monotonic()))
        if gcmd.get_int("RESET", 0):
            lcd.panel_stats = {"dip": [], "key": [], "fence": []}
            lcd.acks_ok = lcd.acks_timeout = 0
        def pct(v):
            v = sorted(v)
            if not v:
                return "n=0"
            return "n=%d median %.0f ms p90 %.0f ms max %.0f ms" % (
                len(v), 1000 * v[len(v) // 2], 1000 * v[int(len(v) * 0.9)], 1000 * v[-1])
        st = getattr(lcd, "panel_stats", {})
        pt = getattr(self, "page_times", [])
        if gcmd.get_int("RESET", 0):
            self.page_times = []
        elif pt:
            agg = {}
            for n, l, t in pt:
                agg.setdefault(n, []).append(t)
            gcmd.respond_info("on-panel page open (command -> last byte drawn): " + "; ".join(
                "%s %s" % (n, pct(v)) for n, v in sorted(agg.items())))
        gcmd.respond_info("on-panel: key -> drawn %s | dip sent -> done %s | fence %s" % (
            pct(st.get("key", [])), pct(st.get("dip", [])), pct(st.get("fence", []))))
        if gcmd.get_int("ACK", None) is not None:
            lcd.ACK_PACING = bool(gcmd.get_int("ACK"))
        gcmd.respond_info("reply pacing %s: %d dips released by replies, %d by timeout" % (
            "on" if lcd.ACK_PACING else "off", getattr(lcd, "acks_ok", 0), getattr(lcd, "acks_timeout", 0)))
        gcmd.respond_info("watchdog restarts: %d; last barriers: %s" % (getattr(lcd, "kicks", 0), getattr(lcd, "_ack_log", [])[-4:]))

    def cmd_DISPLAY_KEY(self, gcmd):
        key = gcmd.get("KEY").lower()
        if key not in ("up", "down", "click", "long_click", "fast_up", "fast_down"):
            raise gcmd.error("KEY must be up, down, click or long_click")
        # safety: a remote press must never start anything. a blind sequence reached Misc
        # and ran AUTO_Z_OFFSET (heat, home, probe, SAVE_CONFIG). Presses are allowed only where a
        # press just navigates (home menu, language page); elsewhere FORCE=1 presses only a
        # verified "Back".
        if key in ("click", "long_click"):
            safe = self.checkkey in (self.MainMenu, self.LanguagePage) and key == "click"
            on_back = {self.SelectFile: lambda: self.select_file.now == 0,
                       self.MacrosPage: lambda: self.mac_sel == 0,
                       self.MorePage: lambda: self.mp_sel == 0 or self.mp_page == "console",
                       self.ObjectsPage: lambda: self.obj_sel == 0,
                       self.print_preview: lambda: self.select_cancel.now == 1}.get(self.checkkey)
            forced_back = bool(gcmd.get_int("FORCE", 0)) and key == "click" and on_back is not None and on_back()
            if not (safe or forced_back):
                raise gcmd.error("DISPLAY_KEY: press refused here (page %s): remote presses only on the "
                                 "home menu / language page, or FORCE=1 on a verified Back" % self.checkkey)
        for _ in range(gcmd.get_int("COUNT", 1, minval=1, maxval=50)):
            self.key_event(key, self.reactor.monotonic())

    def cmd_DISPLAY_REDRAW(self, gcmd):
        self.lcd.invalidate()
        self.Goto_MainMenu()

    def cmd_DISPLAY_PROBE(self, gcmd):
        """Hardware probe: font sizes 1-8 (left) and palette persistence (right):
        top-right box = palette set to red then filled; a text draw follows; bottom-right box
        is filled WITHOUT re-sending the palette. Red bottom box => palette persists."""
        lcd = self.lcd
        self.checkkey = self.IconFinder          # park input; nothing redraws over the probe
        lcd.cancel_bulk()
        lcd.draw_rectangle(1, 0x0000, 0, 0, lcd.screen_width - 1, lcd.screen_height - 1)
        if gcmd.get("MODE", "").lower() == "ypos":
            # vertical ruler at x 0-12 (every 10 px, red every 50); blue boxes y 100-119 and
            # 200-219 with text drawn at the same y in fonts 0/1/2/3 (white on red)
            lcd.draw_rectangle(1, 0x0000, 0, 0, 239, 319)
            for yy in range(0, 320, 10):
                lcd.draw_rectangle(1, 0xF800 if yy % 50 == 0 else 0x07E0, 0, yy, 12 if yy % 50 == 0 else 6, yy)
            for y0 in (100, 200):
                lcd.draw_rectangle(1, 0x001F, 20, y0, 60, y0 + 19)
                for k, f in enumerate((0, 1, 2, 3)):
                    lcd.draw_string(True, f, 0xFFFF, 0xF800, 70 + k * 40, y0, "A")
            gcmd.respond_info("DISPLAY_PROBE ypos drawn")
            return
        if gcmd.get("MODE", "").lower() == "cell":
            # one font: 4 x "M" on blue at (10,10); under it red bars 4*w long for w = 6..32;
            # right of it green bars h tall for h = 8..64. The matching bar gives the cell size.
            size = gcmd.get_int("SIZE")
            lcd.draw_rectangle(1, 0x0000, 0, 0, 239, 319)
            if gcmd.get_int("SOLID", 0):
                lcd.draw_string(True, size, 0x001F, 0x001F, 10, 10, "MMMM")
                lcd.draw_rectangle(1, 0x001F, 10, 150, 49, 169)      # 40 x 20
                lcd.draw_rectangle(1, 0x001F, 10, 200, 129, 259)     # 120 x 60
                gcmd.respond_info("DISPLAY_PROBE cell solid %d" % size)
                return
            lcd.draw_string(True, size, 0xFFFF, 0x001F, 10, 10, "MMMM")
            ws = (6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 20, 22, 24, 28, 32)
            for k, w in enumerate(ws):
                y = 90 + k * 13
                lcd.draw_rectangle(1, 0xF800, 10, y, 10 + 4 * w - 1, y + 5)
            hs = (8, 10, 12, 14, 16, 18, 20, 22, 24, 28, 32, 36, 40, 44, 48, 56, 64)
            for k, h in enumerate(hs):
                x = 150 + k * 5
                lcd.draw_rectangle(1, 0x07E0, x, 10, x + 2, 10 + h - 1)
            gcmd.respond_info("DISPLAY_PROBE cell %d drawn" % size)
            return
        if gcmd.get("MODE", "").lower() == "width3":
            for x in range(0, lcd.screen_width, 20):
                lcd.draw_rectangle(1, 0xF800 if x % 100 == 0 else 0x07E0, x, 0, x, 8)
            y = 12
            for size in (1, 2, 3):
                h = (8, 12, 16, 24)[size]
                for txt in ("iiiiiiiiiiiiiiiiiiiiiiiii", "MMMMMMMMMMMMMMMMMMMMMMMMM", "aaaaaaaaaaaaaaaaaaaaaaaaa", "          |         |"):
                    lcd.draw_string(True, size, 0xFFFF, 0x001F, 0, y, txt)
                    for mx in (60, 120, 180):
                        lcd.draw_rectangle(1, 0xF800, mx, y, mx + 1, y + h - 1)
                    y += h + 3
                y += 4
            gcmd.respond_info("DISPLAY_PROBE width3 drawn")
            self.reactor.register_callback(lambda et: self.Goto_MainMenu(), self.reactor.monotonic() + 40.0)
            return
        if gcmd.get("MODE", "").lower() == "width2":
            for x in range(0, lcd.screen_width, 20):
                lcd.draw_rectangle(1, 0xF800 if x % 100 == 0 else 0x07E0, x, 0, x, 8)
            y = 14
            for size in (6, 7, 8):
                h = {6: 48, 7: 56, 8: 64}[size]
                lcd.draw_string(True, size, 0xFFFF, 0x001F, 0, y, "0123456789012")
                for mx in (60, 120, 180):
                    lcd.draw_rectangle(1, 0xF800, mx, y - 3, mx + 1, y + h + 2)
                y += h + 14
            gcmd.respond_info("DISPLAY_PROBE width2 drawn")
            self.reactor.register_callback(lambda et: self.Goto_MainMenu(), self.reactor.monotonic() + 30.0)
            return
        if gcmd.get("MODE", "").lower() == "width":
            # ruler: ticks every 20 px across the top and bottom; then "0123456789" in sizes 0-5
            for x in range(0, lcd.screen_width, 20):
                lcd.draw_rectangle(1, 0xF800 if x % 100 == 0 else 0x07E0, x, 0, x, 8)
                lcd.draw_rectangle(1, 0xF800 if x % 100 == 0 else 0x07E0, x, 311, x, 319)
            y = 14
            for size in range(0, 6):
                h = (8, 12, 16, 24, 32, 40)[size]
                lcd.draw_string(True, size, 0xFFFF, 0x001F, 0, y, "01234567890123456789012345")
                for mx in (60, 120, 180):           # markers drawn over the text: count digits left of them
                    lcd.draw_rectangle(1, 0xF800, mx, y - 3, mx + 1, y + h + 2)
                y += h + 12
            gcmd.respond_info("DISPLAY_PROBE width pattern drawn; home returns in 30 s")
            self.reactor.register_callback(lambda et: self.Goto_MainMenu(), self.reactor.monotonic() + 30.0)
            return
        y = 2
        for size in range(1, 9):
            cw, ch = lcd.FONT_CELL[size]
            lcd.draw_string(True, size, 0xFFFF, 0x0000, 4, y, "%dA" % size)
            y += ch + 2
        lcd.set_palette(lcd.color_white, 0xF800)          # red
        lcd.byte(lcd.cmd_fill_rectangle); lcd.word(160); lcd.word(10); lcd.word(232); lcd.word(60); lcd.send()
        lcd.draw_string(True, 2, 0x07E0, 0x001F, 160, 70, "txt")    # green on blue text in between
        lcd.byte(lcd.cmd_fill_rectangle); lcd.word(160); lcd.word(100); lcd.word(232); lcd.word(150); lcd.send()
        gcmd.respond_info("DISPLAY_PROBE drawn; home screen returns in 30 s")
        self.reactor.register_callback(lambda et: self.Goto_MainMenu(), self.reactor.monotonic() + 30.0)

    def fl_macro_names(self):
        try:
            objs = self.printer.lookup_objects("gcode_macro")
        except Exception:
            objs = []
        names = []
        for full, _ in objs:
            parts = full.split(None, 1)
            if len(parts) == 2 and not parts[1].startswith("_"):
                names.append(parts[1].upper())
        return sorted(set(names))

    def Goto_Macros(self):
        self.checkkey = self.MacrosPage
        self.mac_sel, self.mac_top, self._mac_armed, self._mac_sent = 0, 0, None, None
        self._mac_names = self.fl_macro_names()
        with self.fl_native():                  # page fill, title, chip and rows: one dip
            self.fl_clear()
            if self.fl_list_pics():
                self.fl_appbar("Macros", "%d" % len(self._mac_names), self.FL_DIM)
            self.fl_macro_rows(full=True)

    def fl_macro_rows(self, full=False):
        if self.fl_list_pics() and self.fl_can_batch():
            with self.fl_native():
                return self.fl_macro_rows(full)
        lcd = self.lcd
        items = ["Back"] + self._mac_names
        self.mac_sel = max(0, min(self.mac_sel, len(items) - 1))
        top0 = self.mac_top
        if self.mac_sel < self.mac_top:
            self.mac_top = self.mac_sel
        if self.mac_sel >= self.mac_top + self.MAC_ROWS:
            self.mac_top = self.mac_sel - self.MAC_ROWS + 1
        scrolled = full or top0 != self.mac_top
        # (the panel's own scroll command left a 1-2 px sliver of the old selection bar on the
        # real TJC3224,, so scrolling repaints rows directly: padded text for plain rows,
        # bar + text only for the old and new selection)
        prev = getattr(self, "_mac_prev", -1)
        bar_row = prev - top0 if prev >= 0 else -1
        armed, sent = self._mac_armed, self._mac_sent
        bars, plain = [], []
        for r in range(self.MAC_ROWS):
            i = self.mac_top + r
            if not scrolled and i not in (self.mac_sel, prev):
                continue
            y = self.MAC_Y0 + r * self.MAC_H
            sel = i == self.mac_sel
            label = items[i][:27] if i < len(items) else ""
            # full repaint: the new selection, the old selection, and the SCREEN row where the
            # old bar physically is (after a scroll that row holds a different item)
            # the stored Back picture paints the full row height (Arabic descenders reach the
            # row's last lines): the screen row that held it gets a full repaint after a scroll
            back_row = scrolled and top0 == 0 and r == 0 and self.fl_list_pics()
            if full or sel or i == prev or r == bar_row or back_row:
                fill = self.FL_PRIMARY if sel else self.FL_PAGE
                bars.append((fill, y, label, sel, i == 0))
            else:
                plain.append((y, label, i == 0))
        # all bar rectangles first (old + new bar swap inside one 10 ms link window: never two
        # bars or none on screen), then the labels; the rectangle already cleared those rows
        for fill, y, label, sel, back in bars:
            if not (back and self.fl_list_pics()):
                lcd.draw_rectangle(1, fill, 4, y, 235, y + self.MAC_H - 3)
        for fill, y, label, sel, back in bars:
            if label:
                self.fl_row_label(y, label, sel, fill, back=back)
        for y, label, back in plain:
            if back and self.fl_list_pics():
                self.fl_row_label(y, label, False, self.FL_PAGE, back=True)
            elif self.rtl:
                lcd.draw_string(True, lcd.font_r8x16, self.FL_TEXT, self.FL_PAGE, 12, y + 2, "%27s" % label)
            else:
                lcd.draw_string(True, lcd.font_r8x16, self.FL_TEXT, self.FL_PAGE, 12, y + 2, "%-27s" % label)
        self._mac_prev = self.mac_sel
        if armed and time.time() - armed[1] < 6:
            self.fl_appbar("Macros", "confirm?", self.FL_WARN)
        elif sent and time.time() - sent[1] < 3:
            self.fl_appbar("Macros", "sent", self.FL_OK)
        else:
            self.fl_appbar("Macros", "%d" % len(self._mac_names), self.FL_DIM)

    def fl_macro_tick(self):
        now = time.time()
        if (self._mac_armed and now - self._mac_armed[1] >= 6) or (self._mac_sent and now - self._mac_sent[1] >= 3):
            if self._mac_armed and now - self._mac_armed[1] >= 6:
                self._mac_armed = None
            if self._mac_sent and now - self._mac_sent[1] >= 3:
                self._mac_sent = None
            self.fl_macro_rows()

    def HMI_Macros(self):
        enc = self.get_encoder_state()
        if enc == self.ENCODER_DIFF_NO:
            return
        n = len(self._mac_names) + 1
        if enc in (self.ENCODER_DIFF_CW, self.ENCODER_DIFF_FAST_CW):
            step = 3 if enc == self.ENCODER_DIFF_FAST_CW else 1
            if self.mac_sel < n - 1:
                self.mac_sel = min(n - 1, self.mac_sel + step); self._mac_armed = None
                self.fl_coalesce("mac", self.fl_macro_rows)
        elif enc in (self.ENCODER_DIFF_CCW, self.ENCODER_DIFF_FAST_CCW):
            step = 3 if enc == self.ENCODER_DIFF_FAST_CCW else 1
            if self.mac_sel > 0:
                self.mac_sel = max(0, self.mac_sel - step); self._mac_armed = None
                self.fl_coalesce("mac", self.fl_macro_rows)
        elif enc == self.ENCODER_DIFF_ENTER:
            if self.mac_sel == 0:
                if getattr(self, "_mac_from_hub", False):
                    self._mac_from_hub = False
                    self.Goto_More("hub", sel=1)
                else:
                    self.Goto_MainMenu()
                return
            name = self._mac_names[self.mac_sel - 1]
            armed = self._mac_armed
            if armed and armed[0] == name and time.time() - armed[1] < 6:
                self._mac_armed, self._mac_sent = None, (name, time.time())
                self.fl_run_gcode(name)
            else:
                self._mac_armed = (name, time.time())
            self.fl_macro_rows()

    # print screen ------------------------------------------------------------------------
    def Draw_Printing_Screen(self):
        lcd = self.lcd
        self.fl_card(26, 278, self.pd.file_name.split("/")[-1][:26] if self.pd.file_name else "Print")
        for i, lab in enumerate(("Z", "Speed", "Flow", "Fan")):
            self.fl_text(8 + i * 58, 232, lab, color=self.FL_DIM, font=lcd.font_r8x12)

    def rd_print_status(self, full=False):
        lcd = self.lcd
        self.fl_heater_rows(176, 26, full, big=False)
        gm = {}
        try:
            gm = self.printer.lookup_object("gcode_move").get_status(self.reactor.monotonic())
        except Exception:
            pass
        z = (gm.get("gcode_position") or [0, 0, 0])[2] if gm else 0
        vals = ("%.2f" % z, "%d%%" % round(self.pd.feedrate_percentage),
                "%d%%" % round(self.pd.extrusion_multiplier), "%d%%" % round(self.pd.fan_speed))
        for i, v in enumerate(vals):
            self.fl_text(8 + i * 58, 246, v, width=7)
        layer, total = self.fl_cur_layer()
        if self.fl_print_pics() and self.checkkey == self.PrintProcess:
            self.fl_text(160, 140, ("%d/%s" % (layer + 1, total)) if layer is not None and total else "",
                         color=self.FL_DIM, font=lcd.font_r8x12, width=9)
        else:
            self.fl_text(112, 140, ("Layer %d/%s" % (layer + 1, total)) if layer is not None and total else "",
                         color=self.FL_DIM, font=lcd.font_r8x12, width=15)

    def rd_print_button(self, i, label, selected):
        lcd = self.lcd
        pics = self.fl_print_pics()
        if pics and self.checkkey == self.PrintProcess:
            x0 = 4 + i * 58
            if self.rtl:
                x0 = 240 - x0 - 55
            if label == "Resume":
                idx = self.fl_pic_id("resume_%s_%s" % (self.ui_lang, "sel" if selected else "normal"))
                if idx is not None:
                    lcd.draw_pictures([(idx, x0, 286, 55, 30, None)])
                    return
            src = pics[1] if selected else pics[0]
            lcd.draw_pictures([(src, x0, 286, 55, 30, (x0, 286))])
            return
        x0 = 4 + i * 58
        fill = self.FL_PRIMARY if selected else self.FL_BTN
        lcd.draw_rectangle(1, fill, x0, 286, x0 + 54, 315)
        lcd.draw_string(True, lcd.font_r8x16, 0xFFFF if selected else self.FL_TEXT, fill,
                        x0 + (55 - 8 * len(label)) // 2, 293, label)

    def rd_print_done(self):
        lcd = self.lcd
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 282, lcd.screen_width - 1, lcd.screen_height - 1)
        lcd.draw_rectangle(1, self.FL_OK, 4, 286, 235, 315)
        lcd.draw_string(True, lcd.font_r8x16, 0xFFFF, self.FL_OK, 28, 293, "Done - press for home")

    # file preview -------------------------------------------------------------------------
    def fl_preview_body(self, full=False):
        lcd = self.lcd
        fname = self.pd.selectedFile or ""
        info = self.rd_job.get(fname) or self.rd_job.cache.get(fname) or {}
        md = info.get("meta") or {}
        pics = bool(self.fl_preview_pics()) and self.checkkey == self.print_preview
        self.fl_thumb(136 if self.rtl else 8, 50, 2, fname, 96)
        est = md.get("estimated_time")
        fil_m = md.get("filament_total")
        fil_g = md.get("filament_weight_total")
        rows = (("Time", self.rd_hm(est) if est else "..."),
                ("Fil.", (("%.1fm" % (fil_m / 1000.0)) + (" %dg" % round(fil_g) if fil_g else "")) if fil_m else "..."),
                ("Layer", ("%.2f mm" % md["layer_height"]) if md.get("layer_height") else "..."),
                ("Height", ("%.1f mm" % md["object_height"]) if md.get("object_height") else "..."),
                ("Slicer", (md.get("slicer") or "...").replace("Slicer", "").replace("slicer", "").strip()[:8] or "..."))
        for i, (lab, val) in enumerate(rows):
            y = 54 + i * 19
            if full and not pics:
                self.fl_text(112, y, lab, color=self.FL_DIM, font=lcd.font_r8x12)
            if len(val) > 8 and lab == "Fil." and fil_g:
                val = "%d g" % round(fil_g)                  # long jobs: weight only
            val = val[:8]
            self.fl_text(168, y, "%8s" % val, font=lcd.font_r8x12)
        base = fname.split("/")[-1]
        self.fl_text(8, 154, base[:28], color=self.FL_DIM, font=lcd.font_r8x12, width=28)
        self.fl_text(8, 168, base[28:56], color=self.FL_DIM, font=lcd.font_r8x12, width=28)
        self.fl_heater_rows(200, 30, full)

    def Goto_MainMenu(self):
        self.checkkey = self.MainMenu
        lcd = self.lcd
        lcd.cancel_bulk()
        if self.fl_pics and not getattr(self, "_fl_lang_chosen", False):
            saved = self.fl_saved_language()
            if saved not in ("en", "ar"):           # never chosen, or reset with LANG=ask
                return self.Goto_Language()
            self.fl_set_language(saved, save=False)
            self._fl_lang_chosen = True
        n, s = self.fl_pic_id("home_%s_normal" % self.ui_lang), self.fl_pic_id("home_%s_sel" % self.ui_lang)
        if n is not None and s is not None:
            y = self.FL_MENU_Y0 + self.select_page.now * self.FL_MENU_H
            if not (self.pd.job_Info or {}).get("filename") and self.rd_job.last_job_stale():
                self.rd_job.request_last_job()
            # the whole page, values included, in ONE native dip: binary text is drawn slowly
            # by the stock program (home took ~390 ms on the panel, native pages ~85 ms)
            with self.fl_native():
                self.lcd.draw_pictures([(n, 0, 0, 240, 320, None), (s, 0, y, 240, self.FL_MENU_H - 2, (0, y))])
                self._fl_page_fresh = True
                self.fl_home_words()
                self.Draw_Main_Status(full=True)
                self._fl_page_fresh = False
            return
        # no full-screen clear (that flashes): every region is painted straight to its final
        # background, top to bottom, then the content (harness/transient.py measures this)
        W = lcd.screen_width - 1
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 0, W, 25)                 # app bar
        self.fl_card(26, 108, "Thermals")
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 109, W, 111)
        # job card background now too (its content comes last): every background is down
        # within ~20 ms, so no row of the previous page survives (240 fps recording)
        lcd.draw_rectangle(1, self.FL_HEAD, 0, 112, W, 131)
        lcd.draw_rectangle(1, self.FL_CARD, 0, 132, W, 196)
        sel = self.select_page.now
        ys = self.FL_MENU_Y0 + sel * self.FL_MENU_H
        ye = ys + self.FL_MENU_H - 3
        lcd.draw_rectangle(1, self.FL_PAGE, 0, 197, W, ys - 1)           # menu area around the bar
        lcd.draw_rectangle(1, self.FL_PAGE, 0, ye + 1, W, lcd.screen_height - 1)
        lcd.draw_rectangle(1, self.FL_PAGE, 0, ys, 3, ye)
        lcd.draw_rectangle(1, self.FL_PAGE, 236, ys, W, ye)
        lcd.draw_rectangle(1, self.FL_PRIMARY, 4, ys, 235, ye)
        for i in range(len(self.FL_ITEMS)):
            y = self.FL_MENU_Y0 + i * self.FL_MENU_H
            on = i == sel
            lcd.draw_string(True, lcd.font_r8x16, 0xFFFF if on else self.FL_TEXT,
                            self.FL_PRIMARY if on else self.FL_PAGE, 16, y + 3, self.FL_ITEMS[i])
        if not (self.pd.job_Info or {}).get("filename") and self.rd_job.last_job_stale():
            self.rd_job.request_last_job()
        self.Draw_Main_Status(full=True)

    # first-start language choice (custom tft) ---------------------------------------------------
    LanguagePage = 42

    def Goto_Language(self):
        self.checkkey = self.LanguagePage
        self._lang_row = 1 if self.ui_lang == "ar" else 0
        self.fl_lang_draw()

    def fl_lang_draw(self):
        idx = self.fl_pic_id("lang_%d" % self._lang_row)
        if idx is not None:
            self.lcd.draw_pictures([(idx, 0, 0, 240, 320, None)])

    def HMI_Language(self):
        st = self.get_encoder_state()
        if st == self.ENCODER_DIFF_NO:
            return
        if st in (self.ENCODER_DIFF_CW, self.ENCODER_DIFF_FAST_CW, self.ENCODER_DIFF_CCW, self.ENCODER_DIFF_FAST_CCW):
            new = 1 if st in (self.ENCODER_DIFF_CW, self.ENCODER_DIFF_FAST_CW) else 0
            if new != self._lang_row:
                self._lang_row = new
                self.fl_lang_draw()
        elif st == self.ENCODER_DIFF_ENTER:
            self.fl_set_language("ar" if self._lang_row else "en")
            self._fl_lang_chosen = True
            self.Goto_MainMenu()

    def get_status(self, eventtime):
        # for installers and UIs: has the panel answered, at which speed, is an upload running
        return {"panel": bool(getattr(self, "panel_ok", False)), "link_baud": self.link_baud,
                "flashing": bool(getattr(self, "_flashing", False))}

    def cmd_DISPLAY_FLASH(self, gcmd):
        """Upload a tjc.tft to the screen over the serial bridge (TJC whmi-wri protocol): no SD card.
        The printer must be idle. If the screen does not answer the start command, nothing is
        written and the normal UI is restored. Recovery for a failed transfer: SD card (TJC_SET)."""
        path = os.path.expanduser(gcmd.get("FILE"))
        if not os.path.isfile(path):
            raise gcmd.error("DISPLAY_FLASH: no such file %s" % path)
        st = self.pd.status
        if st in ("printing", "paused"):
            raise gcmd.error("DISPLAY_FLASH refused: printer is %s" % st)
        data = open(path, "rb").read()
        if len(data) < 1024 or data[0x15] != 100:
            raise gcmd.error("DISPLAY_FLASH: %s is not a TJC T1 tft" % path)
        dry = gcmd.get_int("PROBE_ONLY", 0)
        if not getattr(self, "panel_ok", False):
            raise gcmd.error("DISPLAY_FLASH: the screen has not answered yet (link check still running); "
                             "try again in a few seconds")
        lcd, reactor = self.lcd, self.reactor
        if self.link_baud != 115200 and not dry:
            # uploads run at 115200 (the tested speed): move the panel there, hold it across the
            # restart, and ask for the command again. The hold is released when the flash ends.
            lcd._raw_write(lcd.NATIVE_EXIT + b"baud=115200" + lcd.NATIVE_END)
            reactor.pause(reactor.monotonic() + 0.2)
            gcmd.respond_info("DISPLAY_FLASH: screen link set to 115200 for the update; Klipper restarts now. "
                              "Run DISPLAY_FLASH FILE=%s again when it is ready." % gcmd.get("FILE"))
            self._next_baud = 115200
            self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_baud VALUE=115200\n"
                              "SAVE_VARIABLE VARIABLE=display_baud_hold VALUE=1\n"
                              "SAVE_VARIABLE VARIABLE=display_baud_tries VALUE=0\nRESTART")
            return
        self._flashing = True
        old_budget = lcd.TX_BUDGET
        try:
            lcd.cancel_bulk(); lcd._txq = bytearray(); lcd._tx_barriers = []
            self._raw_rx = bytearray()

            def wait_ack(timeout):
                end = reactor.monotonic() + timeout
                while reactor.monotonic() < end:
                    if not lcd._txq and 0x05 in self._raw_rx:
                        del self._raw_rx[:self._raw_rx.index(0x05) + 1]
                        return True
                    reactor.pause(reactor.monotonic() + 0.01)
                return False

            def send(b):
                lcd._txq += b
                reactor.update_timer(lcd._tx_timer, max(reactor.monotonic(), lcd._tx_next_ok))

            lcd.TX_BUDGET = min(80, max(lcd.TX_BUDGET, 48))
            if dry:
                # probe only: the start command would commit the screen to a download, so send the
                # parse-exit and a harmless query instead and report what the screen says
                send(lcd.NATIVE_EXIT + b"get dim\xff\xff\xff")
                reactor.pause(reactor.monotonic() + 1.0)
                gcmd.respond_info("DISPLAY_FLASH probe: native reply %s" % bytes(self._raw_rx).hex(" "))
                return
            send(lcd.NATIVE_EXIT + b"whmi-wri %d,115200,0\xff\xff\xff" % len(data))
            if not wait_ack(3.0):
                gcmd.respond_info("DISPLAY_FLASH: screen did not accept the upload (no 0x05); nothing written")
                return
            gcmd.respond_info("DISPLAY_FLASH: screen accepted, sending %d bytes" % len(data))
            t0 = reactor.monotonic(); last = -1
            for off in range(0, len(data), 4096):
                send(data[off:off + 4096])
                if not wait_ack(10.0):
                    raise gcmd.error("DISPLAY_FLASH: no ack at byte %d of %d - flash the screen from "
                                     "an SD card (TJC_SET) or run DISPLAY_FLASH again" % (off, len(data)))
                pct = (off + 4096) * 100 // len(data)
                if pct // 5 != last:
                    last = pct // 5
                    gcmd.respond_info("DISPLAY_FLASH %d%% (%.0f s)" % (min(pct, 100), reactor.monotonic() - t0))
            gcmd.respond_info("DISPLAY_FLASH done in %.0f s; screen restarts with the new file" % (reactor.monotonic() - t0))
        finally:
            lcd.TX_BUDGET = old_budget
            self._raw_rx = None
            self._flashing = False
            lcd.invalidate()
            # whatever happened, bring the stock parser back and redraw
            send_back = b"page 0\xff\xff\xff"
            if not dry:
                reactor.pause(reactor.monotonic() + 6.0)
            lcd._txq += send_back
            reactor.update_timer(lcd._tx_timer, reactor.monotonic())
            reactor.pause(reactor.monotonic() + 4.0)
            lcd._txq += b"recmod=1\xff\xff\xff"
            reactor.update_timer(lcd._tx_timer, reactor.monotonic())
            reactor.pause(reactor.monotonic() + 0.5)
            self.lcd.handshake() if hasattr(self.lcd, "handshake") else None
            self.Goto_MainMenu()
            if not dry:
                # the panel rebooted at 115200: release the hold and negotiate the fast link again
                self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_baud_hold VALUE=0")
                self._baud_t0, self._baud_wait = None, 0
                reactor.register_timer(self.fl_baud_check, reactor.monotonic() + 4.0)

    def fl_wake(self):
        """A remote page change counts as activity: undim like a knob turn would."""
        self.time_since_movement = 0
        if getattr(self, "is_dimmed", False):
            self.lcd.set_backlight_brightness(40)
            self.is_dimmed = False

    def cmd_DISPLAY_SHOW(self, gcmd):
        page = gcmd.get("PAGE", "home").lower()
        self.fl_wake()
        if gcmd.get_int("TIME", 0) and hasattr(self.lcd, "_txq"):
            # on-panel page time: command -> the panel confirms the LAST byte of the page drawn
            # (an empty dip queued after the page; its marker returns only when all is done)
            t0 = self.reactor.monotonic()
            self._cmd_show(gcmd, page)
            self.lcd.draw_pictures([])
            mid = self.lcd._mark_id
            name = page + ("/" + gcmd.get("SUB", "hub").lower() if page == "more" else "")
            def done(now, name=name, t0=t0):
                self.page_times = getattr(self, "page_times", []) + [(name, self.ui_lang, now - t0)]
            self.lcd.__dict__.setdefault("_mark_cb", {})[mid] = done
            return
        self._cmd_show(gcmd, page)

    def _cmd_show(self, gcmd, page):
        if getattr(self, "_flashing", False):
            raise gcmd.error("DISPLAY_SHOW: screen is being flashed")
        if page == "preview":
            if (self.pd.job_Info or {}).get("state") in ("printing", "paused"):
                raise gcmd.error("DISPLAY_SHOW: no preview while a job is active")
            self.pd.selectedFile = gcmd.get("FILE")
            self.checkkey = self.print_preview
            self.select_confirm.now, self.select_cancel.now = 0, 1     # Back selected: a press only returns
            self.lcd.invalidate()
            self.Draw_Print_Preview()
        elif page == "print":
            if (self.pd.job_Info or {}).get("state") in ("printing", "paused"):
                raise gcmd.error("DISPLAY_SHOW: a job is active; the print page is already live")
            self.lcd.invalidate()
            self.Goto_PrintProcess()          # look only: the next status tick returns home
        elif page == "macros":
            self.Goto_Macros()
        elif page == "more":
            sub = gcmd.get("SUB", "hub").lower()
            if sub not in ("hub", "fans", "tuning", "mesh", "timelapse", "history", "console", "system"):
                raise gcmd.error("DISPLAY_SHOW PAGE=more SUB=hub|fans|tuning|mesh|timelapse|history|console|system")
            self.Goto_More(sub)
        elif page == "objects":
            self.Goto_Objects()
        elif page == "home":
            self.lcd.invalidate()
            self.Goto_MainMenu()
        else:
            raise gcmd.error("DISPLAY_SHOW PAGE=home|preview|macros|objects")

    def cmd_DISPLAY_LANGUAGE(self, gcmd):
        self.fl_wake()
        lang = gcmd.get("LANG", "").lower()
        second = getattr(self, "lang2_code", "ar")
        if lang in (second, getattr(self, "lang2", "arabic")):
            lang = "ar"                                  # the file's second-language slot
        if lang not in ("en", "ar", "ask"):
            raise gcmd.error("DISPLAY_LANGUAGE LANG=en|%s|ask (ask = forget the choice, show the language page)" % second)
        if not self.fl_pics:
            raise gcmd.error("DISPLAY_LANGUAGE needs custom_tft: True (the translated pages live in the custom tjc.tft)")
        if lang == "ask":
            self.fl_run_gcode("SAVE_VARIABLE VARIABLE=display_language VALUE='\"\"'")
            self.fl_set_language("en", save=False)
            self._fl_lang_chosen = False
            self.lcd.invalidate()
            self.Goto_Language()
            return
        self.fl_set_language(lang)
        self._fl_lang_chosen = True
        self.lcd.invalidate()
        if self.checkkey == self.PrintProcess:       # stay on the live print page
            self.Goto_PrintProcess()
        else:
            self.Goto_MainMenu()

    def fl_print_pics(self):
        n, s = self.fl_pic_id("print_%s_normal" % self.ui_lang), self.fl_pic_id("print_%s_sel" % self.ui_lang)
        return (n, s) if n is not None and s is not None else None

    def Goto_PrintProcess(self):
        if self.fl_print_pics() and self.fl_can_batch():
            self.checkkey = self.PrintProcess
            with self.fl_native():                # whole page in one native dip
                return self.Goto_PrintProcess()
        self.checkkey = self.PrintProcess
        self._rd_pbar = None
        self._fl_title = None
        pics = self.fl_print_pics()

        def buttons():
            self.show_tune()
            if self.pd.printingIsPaused():
                self.show_continue()
            else:
                self.show_pause()
            self.show_stop()
            self.show_parts()
        if pics:
            # every picture first (page, title word, the four buttons merge into ONE dip), then
            # text: text between pictures forced a second dip and its ~0.15 s wait
            self.lcd.cancel_bulk()
            self.lcd.draw_pictures([(pics[0], 0, 0, 240, 320, None)])
            key = "title_paused" if self.pd.printingIsPaused() else "title_printing"
            if self.fl_word(key, 0, 2, 150, 22):
                self._fl_title = (key, self.ui_lang)
            buttons()
            name = self.pd.file_name.split("/")[-1][:26] if self.pd.file_name else ""
            self.fl_text(8, 28, name, bg=self.FL_HEAD, width=26)
        else:
            self.fl_bg_card_page([(4 + i * 58, 58 + i * 58) for i in range(4)])
            self.Draw_Printing_Screen()
        self.fl_thumb(136 if self.rtl else 8, 50, 2, self.pd.file_name, 96)
        if not pics:
            buttons()
        self.Draw_Print_ProgressBar()
        self.Draw_Print_ProgressElapsed()
        self.Draw_Print_ProgressRemain()
        self.rd_print_status(full=True)

    def Goto_ManualProbe_Menu(self):
        self.checkkey = self.ManualProbeProcess
        self.Clear_Screen()
        self.Draw_Manual_Probe_Menu(draw_static_elements=True)

    # --------------------------------------------------------------#
    # --------------------------------------------------------------#

    def Clear_Title_Bar(self):
        self.lcd.draw_rectangle(
            1,
            self.color_background_grey,
            0,
            0,
            self.lcd.screen_width,
            self.HEADER_HEIGHT,
        )

    def Clear_Menu_Area(self):
        self.lcd.draw_rectangle(
            1,
            self.color_background_black,
            0,
            self.HEADER_HEIGHT,
            self.lcd.screen_width,
            self.STATUS_Y,
        )

    def Clear_Status_Area(self):
        self.lcd.draw_rectangle(
            1,
            self.color_background_black,
            0,
            self.STATUS_Y,
            self.lcd.screen_width,
            self.lcd.screen_height,
        )

    def Clear_Main_Window(self):
        if hasattr(self.lcd, "cancel_bulk"):
            self.lcd.cancel_bulk()
        self.Clear_Title_Bar()
        self.Clear_Menu_Area()
        if not getattr(self.lcd, "status_valid", True):
            # coming from a full-screen page: its bottom rows would show under the new page
            # until the status bar is redrawn at the end (~125 ms, 240 fps recording)
            self.Clear_Status_Area()

    def Clear_Screen(self):
        if hasattr(self.lcd, "cancel_bulk"):
            self.lcd.cancel_bulk()
        self.Clear_Title_Bar()
        self.Clear_Menu_Area()
        self.Clear_Status_Area()

    def Clear_Popup_Area(self):
        self.Clear_Title_Bar()
        self.lcd.draw_rectangle(
            1,
            self.color_background_black,
            0,
            31,
            self.lcd.screen_width,
            self.lcd.screen_height,
        )

    def Popup_window_PauseOrStop(self):
        self.Clear_Main_Window()
        if self.select_print.now == 1:
            self.lcd.draw_icon(
                True,
                self.selected_language,
                self.icon_popup_pause_print,
                15,
                self.HEADER_HEIGHT + 50,
            )

        elif self.select_print.now == 2:
            self.lcd.draw_icon(
                True,
                self.selected_language,
                self.icon_popup_stop_print,
                15,
                self.HEADER_HEIGHT + 50,
            )
        self.lcd.draw_rectangle(
            0, self.color_white, 15, self.HEADER_HEIGHT + 50, 225, 195
        )
        self.select_cancel.set(1) # Cancel is the default option, so leave it hovered
        self.select_confirm.reset()
        self.Draw_Confirm_Cancel_Buttons()

    def Popup_Window_Home(self):
        """
        Displays a popup window indicating that the printer is homing.
        """
        self.Clear_Main_Window()
        self.lcd.draw_icon(
            True,
            self.selected_language,
            self.icon_popup_homing,
            18,
            self.HEADER_HEIGHT + 60,
        )

    def Popup_Window_ETempTooLow(self):
        """
        Displays a popup window indicating that the extruder temperature is too low.
        """
        self.Clear_Main_Window()
        self.lcd.draw_rectangle(
            1, self.color_popup_background, 15, self.HEADER_HEIGHT + 50, 225, 195
        )
        self.lcd.draw_icon(
            True,
            self.selected_language,
            self.icon_popup_nozzle_temp_too_low,
            15,
            self.HEADER_HEIGHT + 50,
        )
        self.lcd.draw_rectangle(
            0, self.color_white, 15, self.HEADER_HEIGHT + 50, 225, 195
        )

        # Draw ok button
        self.lcd.draw_icon(
            True, self.selected_language, self.icon_confirm_button, 80, 154
        )
        self.lcd.draw_rectangle(0, self.color_white, 80, 154, 160, 185)

    def Draw_FeatureNotAvailable_Popup(self):
        """
        Displays a popup window indicating that this feature is not available.
        """
        # self.Clear_Main_Window()
        self.lcd.draw_rectangle(
            1, self.color_popup_background, 15, self.HEADER_HEIGHT + 50, 225, 195
        )
        self.lcd.draw_rectangle(
            0, self.color_white, 15, self.HEADER_HEIGHT + 50, 225, 195
        )
        # Draw text with "Feature not available on the screen. Please use klipper"
        self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_popup_background,
            20,
            self.HEADER_HEIGHT + 55,
            "Feature not available on",
        )
        self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_popup_background,
            20,
            self.HEADER_HEIGHT + 75,
            "the screen yet, please",
        )
        self.lcd.draw_string(
            False,
            self.lcd.font_8x8,
            self.color_white,
            self.color_popup_background,
            20,
            self.HEADER_HEIGHT + 95,
            "use the klipper interface.",
        )
        # Draw ok button
        self.lcd.draw_icon(
            True, self.selected_language, self.icon_confirm_button, 80, 154
        )
        self.lcd.draw_rectangle(0, self.color_white, 80, 154, 160, 185)

    def show_popup(self, message=""):
        try:
            if not message or len(message) == 0:
                return

            self.time_since_movement = 0
            if hasattr(self.lcd, "cancel_bulk"):
                self.lcd.cancel_bulk()          # a queued thumbnail/layer must not paint over it
            if self.checkkey != self.MessagePopup:
                self.popup_caller = self.checkkey
            self.checkkey = self.MessagePopup

            # Given the message length, split it into multiple lines
            padding = 15
            max_line = int((self.lcd.screen_width - padding * 4) / self.MENU_CHR_W)
            lines = textwrap.wrap(message, width=max_line)

            # Calculate sizing
            line_height = 18
            button_height = 31
            height = line_height * len(lines) + button_height + padding * 3
            y = (self.lcd.screen_height - self.HEADER_HEIGHT) / 2 - height / 2 + self.HEADER_HEIGHT

            # Draw the outline and fill
            self.lcd.draw_rectangle(1, self.color_popup_background, padding, y, self.lcd.screen_width - padding, y + height)
            self.lcd.draw_rectangle(0, self.color_white, padding, y, self.lcd.screen_width - padding, y + height)

            # Draw each line
            y += padding
            for line in lines:
                self.lcd.draw_string(
                    False,
                    self.lcd.font_8x8,
                    self.color_white,
                    self.color_popup_background,
                    padding * 2,
                    y,
                    line.strip()
                )
                y += line_height 
            
            # Draw ok button
            y += padding
            self.lcd.draw_icon(True, self.selected_language, self.icon_confirm_button, 80, y)
            self.lcd.draw_rectangle(0, self.color_white, 80, y, 160, y + 31)
        except Exception as e:
            # I imagine that on an extreme scenario where firmware_restart is called and this tries to communicate with the LCD
            # This could error out, very unlikely scenario, but either way it's better to catch it and log it
            self.error("Error in show_popup: %s" % e)

    def Erase_Menu_Cursor(self, line):
        self.lcd.draw_rectangle(
            1,
            self.color_background_black,
            0,
            self.MBASE(line) - 18,
            14,
            self.MBASE(line + 1) - 20,
        )

    def Erase_Menu_Text(self, line):
        self.lcd.draw_rectangle(
            1,
            self.color_background_black,
            self.LBLX,
            self.MBASE(line) - 14,
            271,
            self.MBASE(line) + 28,
        )

    def Move_Highlight(self, ffrom, newline):
        self.Erase_Menu_Cursor(newline - ffrom)
        self.Draw_Menu_Cursor(newline)

    def Add_Menu_Line(self):
        self.Move_Highlight(1, self.MROWS)
        self.lcd.draw_line(
            self.color_line,
            18,
            self.MBASE(self.MROWS + 1) - 22,
            238,
            self.MBASE(self.MROWS + 1) - 22,
        )

    def Scroll_Menu(self, dir):
        self.lcd.move_screen_area(
            dir,
            self.MLINE,
            self.color_background_grey,
            12,
            self.HEADER_HEIGHT,
            self.lcd.screen_width - 1,
            self.STATUS_Y,
        )
        # the panel does not fill the vacated band: blank it in the same burst so the old row
        # never shows twice while the new item is drawn (seen frame by frame)
        if dir == self.scroll_down:
            y0, y1 = self.HEADER_HEIGHT, self.HEADER_HEIGHT + self.MLINE - 1
        else:
            y0, y1 = self.STATUS_Y - self.MLINE + 1, self.STATUS_Y
        self.lcd.draw_rectangle(1, self.color_background_black, 12, y0, self.lcd.screen_width - 1, y1)
        if dir == self.scroll_down:
            self.Move_Highlight(-1, 0)
        elif dir == self.scroll_up:
            self.Add_Menu_Line()

    # Redraw the first set of SD Files
    def Redraw_SD_List(self):
        self.select_file.reset()
        self.index_file = self.MROWS
        self.Clear_Menu_Area()  # Leave title bar unchanged, clear only middle of screen
        self.Draw_Back_First()
        fl = self.pd.GetFiles()
        ed = len(fl)
        if ed > 0:
            if ed > self.MROWS:
                ed = self.MROWS
            for i in range(ed):
                self.Draw_SDItem(i, i + 1)
        else:
            self.lcd.draw_string_centered(
                False,
                self.lcd.font_16x32,
                self.color_white,
                self.color_background_black,
                14,
                32,
                self.lcd.screen_width / 2,
                self.lcd.screen_height / 2,
                "No Media"
            )

    def CompletedHoming(self):
        self.pd.HMI_flag.home_flag = False
        if self.checkkey == self.Last_Prepare:
            self.checkkey = self.Prepare
            self.select_prepare.now = self.PREPARE_CASE_HOME
            self.index_prepare = self.MROWS
            self.Draw_Prepare_Menu()
        elif self.checkkey == self.Back_Main:
            self.pd.HMI_ValueStruct.print_speed = self.pd.feedrate_percentage = 100
            # dwin_zoffset = TERN0(HAS_BED_PROBE, probe.offset.z)
            # planner.finish_and_disable()
            self.Goto_MainMenu()

    # --------------------------------------------------------------#
    # --------------------------------------------------------------#

    def icon_Print(self):
        self.rd_menu_row(0, self.select_page.now == 0)

    def icon_Prepare(self):
        self.rd_menu_row(1, self.select_page.now == 1)

    def icon_Control(self):
        self.rd_menu_row(2, self.select_page.now == 2)

    def icon_Misc(self, show):
        self.rd_menu_row(3, show)

    def icon_StartInfo(self, show):
        self.rd_menu_row(3, show)

    def show_tune(self):
        self.rd_print_button(0, "Tune", self.select_print.now == 0)

    def show_continue(self):
        self.rd_print_button(1, "Resume", self.select_print.now == 1)

    def show_pause(self):
        self.rd_print_button(1, "Pause", self.select_print.now == 1)

    def show_stop(self):
        self.rd_print_button(2, "Stop", self.select_print.now == 2)

    def Item_Prepare_Move(self, row):
        # Draw Move icon and text
        self.draw_move_en(self.MBASE(row))
        self.Draw_Menu_Line_With_Only_Icons(
            row, self.icon_axis, self.icon_TEXT_move_axis
        )
        self.Draw_More_Icon(row)

    def Item_Prepare_Disable(self, row):
        # Draw Disable Stepper icon and text
        self.Draw_Menu_Line_With_Only_Icons(
            row, self.icon_close_motor, self.icon_TEXT_disable_stepper
        )

    def Item_Prepare_Home(self, row):
        # Draw auto home icon and text
        self.Draw_Menu_Line_With_Only_Icons(
            row, self.icon_homing, self.icon_TEXT_auto_home
        )

    def Item_Prepare_Offset(self, row):
        if self.pd.HAS_BED_PROBE:
            # Draw Z-offset icon and text, iv available
            self.Draw_Menu_Line_With_Only_Icons(
                row, self.icon_z_offset, self.icon_TEXT_Z_Offset
            )
            self.lcd.draw_signed_float(
                True,
                self.lcd.font_8x8,
                self.color_white,
                self.color_background_black,
                2,
                3,
                175,
                self.MBASE(row) - 10,
                self.pd.BABY_Z_VAR * 100,
            )
        else:
            # If not, dont write text, only icon
            self.Draw_Menu_Line(row, self.icon_set_home, "...")

    def Item_Prepare_PLA(self, row):
        # Draw preheat pla icon and text
        self.Draw_Menu_Line_With_Only_Icons(
            row, self.icon_preheat_pla, self.icon_TEXT_preheat_pla
        )

    def Item_Prepare_TPU(self, row):
        # Draw preheat tpu icon and text
        self.Draw_Menu_Line_With_Only_Icons(
            row, self.icon_preheat_tpu, self.icon_TEXT_preheat_tpu
        )

    def Item_Prepare_Cool(self, row):
        # Draw cooldown icon and text
        self.Draw_Menu_Line_With_Only_Icons(
            row, self.icon_cool, self.icon_TEXT_cooldown
        )

    # --------------------------------------------------------------#
    # --------------------------------------------------------------#

    def EachMomentUpdate(self, eventtime):
        if getattr(self, "_flashing", False):
            return eventtime + self._update_interval
        self.lcd.busy = self.pd.status in ("printing", "paused")   # link shared with motion
        if hasattr(self.lcd, "kick"):
            self.lcd.kick()
        # variable update
        update = self.pd.update_variable()
        if self.last_status != self.pd.status:
            self.last_status = self.pd.status
            if self.pd.status == "printing":
                self.Goto_PrintProcess()
            elif self.pd.status in ["operational", "complete", "standby", "cancelled"]:
                self.Goto_MainMenu()
            elif self.pd.status == "error":
                self.show_popup(self.printer.get_state_message())

        if self.is_manual_probe_active():
            if self.checkkey != self.ManualProbeProcess:
                self.Goto_ManualProbe_Menu()

            # Ensure the status area won't redraw
            update = False
        elif self.checkkey == self.ManualProbeProcess:
            self.Goto_MainMenu()

        if self.checkkey == self.PrintProcess:
            if self.pd.HMI_flag.print_finish and not self.pd.HMI_flag.done_confirm_flag:
                self.pd.HMI_flag.print_finish = False
                self.pd.HMI_flag.done_confirm_flag = True
                self.Draw_Print_ProgressBar(100)
                self.rd_print_done()
            elif self.pd.HMI_flag.pause_flag != self.pd.printingIsPaused():
                # print status update
                self.pd.HMI_flag.pause_flag = self.pd.printingIsPaused()
                if self.pd.HMI_flag.pause_flag:
                    self.show_continue()
                else:
                    self.show_pause()
            self.Draw_Print_ProgressBar()
            self.Draw_Print_ProgressElapsed()
            self.Draw_Print_ProgressRemain()

        if self.pd.HMI_flag.home_flag:
            if self.pd.ishomed():
                self.CompletedHoming()

        # If not in the following, draw the status area
        status_area_blocklist = [self.MainMenu, self.MessagePopup, self.Misc, self.ManualProbeProcess, self.IconFinder, self.PrintProcess, self.print_preview, self.ObjectsPage, self.MacrosPage, self.LanguagePage, self.MorePage]
        if update and self.checkkey == self.PrintProcess:
            self.rd_print_status()
        if self.checkkey == self.ObjectsPage:
            self.fl_obj_tick()
        if self.checkkey == self.MacrosPage:
            self.fl_macro_tick()
        if self.checkkey == self.MorePage:
            self.mp_tick()
        if update and self.checkkey == self.print_preview:
            self.fl_heater_rows(200, 30, False)
        # every 60 s forget what the LCD layer thinks is on screen, so a frame lost on the
        # MCU link can never leave a stale number (identical opaque redraw = no flicker)
        self._refresh_ticks = getattr(self, "_refresh_ticks", 0) + self._update_interval
        if self._refresh_ticks >= 60 and hasattr(self.lcd, "invalidate"):
            self._refresh_ticks = 0
            self.lcd.invalidate()
            update = True
        if update and self.checkkey not in status_area_blocklist:
            self.Draw_Status_Area(update, partial=True)
        elif update and self.checkkey == self.MainMenu:
            self.Draw_Main_Status()

        # Check for errors and/or incoming messages
        if self.display_status is not None and self.display_status.message and len(self.display_status.message) > 0 and self.last_display_status != self.display_status.message:
            self.show_popup(self.display_status.message)
            self.last_display_status = self.display_status.message

        self.time_since_movement += self._update_interval
        if (self.time_since_movement >= self.display_dim_timeout) & (not self.is_dimmed):
            self.lcd.set_backlight_brightness(5)
            self.is_dimmed = True
        elif (self.time_since_movement < self.display_dim_timeout) & (self.is_dimmed):
            self.lcd.set_backlight_brightness(40)
            self.is_dimmed = False

        return eventtime + self._update_interval

    def encoder_has_data(self):
        if self.checkkey == self.MainMenu:
            self.HMI_MainMenu()
        elif self.checkkey == self.SelectFile:
            self.HMI_SelectFile()
        elif self.checkkey == self.Prepare:
            self.HMI_Prepare()
        elif self.checkkey == self.Control:
            self.HMI_Control()
        elif self.checkkey == self.PrintProcess:
            self.HMI_Printing()
        elif self.checkkey == self.ObjectsPage:
            self.HMI_Objects()
        elif self.checkkey == self.MacrosPage:
            self.HMI_Macros()
        elif self.checkkey == self.MorePage:
            self.HMI_More()
        elif self.checkkey == self.LanguagePage:
            self.HMI_Language()
        elif self.checkkey == self.Print_window:
            self.HMI_PauseOrStop()
        elif self.checkkey == self.AxisMove:
            self.HMI_AxisMove()
        elif self.checkkey == self.TemperatureID:
            self.HMI_Temperature()
        elif self.checkkey == self.Motion:
            self.HMI_Motion()
        elif self.checkkey == self.Info:
            self.HMI_Info()
        elif self.checkkey == self.Tune:
            self.HMI_Tune()
        elif self.checkkey == self.PLAPreheat:
            self.HMI_PLAPreheatSetting()
        elif self.checkkey == self.TPUPreheat:
            self.HMI_TPUPreheatSetting()
        elif self.checkkey == self.MaxSpeed:
            self.HMI_MaxSpeed()
        elif self.checkkey == self.MaxAcceleration:
            self.HMI_MaxAcceleration()
        elif self.checkkey == self.MaxJerk:
            self.HMI_MaxJerk()
        elif self.checkkey == self.Step:
            self.HMI_Step()
        elif self.checkkey == self.Move_X:
            self.HMI_Move_X()
        elif self.checkkey == self.Move_Y:
            self.HMI_Move_Y()
        elif self.checkkey == self.Move_Z:
            self.HMI_Move_Z()
        elif self.checkkey == self.Extruder:
            self.HMI_Move_E()
        elif self.checkkey == self.ETemp:
            self.HMI_ETemp()
        elif self.checkkey == self.Homeoffset:
            self.HMI_Zoffset()
        elif self.checkkey == self.BedTemp:
            self.HMI_BedTemp()
        # elif self.checkkey == self.FanSpeed:
        #     self.HMI_FanSpeed()
        elif self.checkkey == self.PrintSpeed:
            self.HMI_PrintSpeed()
        elif self.checkkey == self.MaxSpeed_value:
            self.HMI_MaxFeedspeedXYZE()
        elif self.checkkey == self.MaxAcceleration_value:
            self.HMI_MaxAccelerationXYZE()
        elif self.checkkey == self.MaxJerk_value:
            self.HMI_MaxJerkXYZE()
        elif self.checkkey == self.Step_value:
            self.HMI_StepXYZE()
        elif self.checkkey == self.FeatureNotAvailable:
            self.HMI_FeatureNotAvailable()
        elif self.checkkey == self.ManualProbeProcess:
            self.HMI_ManualProbe()
        elif self.checkkey == self.Misc:
            self.HMI_Misc()
        elif self.checkkey == self.MessagePopup:
            self.HMI_MessagePopup()
        elif self.checkkey == self.IconFinder:
            self.HMI_IconFinder()
        elif self.checkkey == self.print_preview:
            self.HMI_PrintPreview()

        self.time_since_movement = 0

    def log(self, msg, *args, **kwargs):
        if self._logging:
            logging.info("E3V3SE Display: " + str(msg))

    def error(self, msg, *args, **kwargs):
        logging.error("E3V3SE Display: " + str(msg))

def load_config(config):
    return E3v3seDisplay(config)

def load_config_prefix(config):
    return E3v3seDisplayMacro(config)
