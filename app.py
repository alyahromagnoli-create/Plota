"""Offline scientific plotting desktop with self-contained portable packaging."""
from pathlib import Path
import os
import sys

from app_paths import locations
RESOURCE, BASE, RUNTIME = locations(__file__,sys.executable,getattr(sys,'frozen',False),os.environ.get('PLOTA_HOME'))
RUNTIME.mkdir(parents=True, exist_ok=True)
for _name in ('MPLCONFIGDIR', 'TEMP', 'TMP', 'XDG_CACHE_HOME'):
    _folder = RUNTIME / _name.lower()
    _folder.mkdir(exist_ok=True)
    os.environ[_name] = str(_folder)
sys.dont_write_bytecode = True

import argparse
import copy
import shutil
import json
import traceback
from types import SimpleNamespace
from datetime import datetime
if sys.platform == 'win32':
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        ctypes.windll.user32.SetProcessDPIAware()

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from tkinterdnd2 import TkinterDnD, DND_FILES, COPY, REFUSE_DROP
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from dataio import load_file, SUPPORTED_EXTENSIONS
from engine import new_project, new_panel, new_layer, render_project, dimensions_for_ratio, ratio_for_dimensions
from engine import STYLE_NAMES, layer_style
from engine import PLOT_NAMES
from palette_ui import PalettePicker
from chart_library import ChartLibrary
from exporter import export_bundle, save_project, load_project

COLORS = ['#2563eb', '#e67e22', '#0d9488', '#9333ea', '#dc2626', '#475569']
KINDS = PLOT_NAMES
SAMPLE_KINDS = {'hist','kde','ecdf','box','violin','raincloud','ridgeline'}
FITS = {'无拟合': 'none', '线性拟合': 'linear', '二次拟合': 'quadratic'}


class App(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title('Plota')
        self._brand_icon=None
        icon_file=RESOURCE/'assets'/'plota.ico'
        if icon_file.exists():
            self.iconbitmap(default=str(icon_file))
            from PIL import Image, ImageTk
            with Image.open(icon_file) as icon_image:
                self._brand_icon=ImageTk.PhotoImage(icon_image.resize((40,40),Image.Resampling.LANCZOS),master=self)
        self.geometry(f'{min(1450, self.winfo_screenwidth() - 40)}x{min(940, self.winfo_screenheight() - 80)}')
        self.minsize(min(1150, self.winfo_screenwidth() - 40), min(740, self.winfo_screenheight() - 80))
        self.configure(bg='#ffffff')
        self.project = new_project()
        self.datasets = {}
        self.panel_index = 0
        self.layer_index = None
        self.dataset_ids = []
        self.last_error = None
        self._drop_active=False
        self._drop_bounds=None
        self._syncing_global=False
        self._palette_picker=None
        self._build()
        self.sync_global()
        self.sync_panels()
        self.refresh()

    def safe(self, fn):
        def run(*args):
            try:
                return fn(*args)
            except Exception as exc:
                self.report_error(exc)
        return run

    def report_error(self, exc):
        self.last_error = str(exc)
        self.status_var.set('操作未完成：' + str(exc))
        messagebox.showerror('请检查输入', str(exc), parent=self)

    def _build(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        ink, accent, edge = '#161616', '#191919', '#E4E4E4'
        style.configure('.', font=('Microsoft YaHei UI', 9), background='white', foreground=ink)
        style.configure('TButton', padding=(8, 4), background='white', foreground=ink,
                        relief='flat', bordercolor=edge, lightcolor='white', darkcolor='white')
        style.map('TButton', background=[('disabled', 'white'), ('pressed', '#303030'), ('active', '#F3F3F3')],
                  foreground=[('disabled', '#888888'), ('pressed', 'white')],
                  bordercolor=[('pressed', '#303030'), ('focus', '#171717'), ('active', '#BBBBBB')])
        style.configure('Picked.TButton', background='#EAEAEA', bordercolor='#171717')
        style.configure('Settling.TButton', background='#F5F5F5', bordercolor='#888888')
        style.configure('Quiet.TButton', bordercolor='white', anchor='w')
        style.configure('Accent.TButton', background=accent, foreground='white',
                        lightcolor=accent, darkcolor=accent, bordercolor=accent, padding=(10, 6))
        style.map('Accent.TButton', background=[('pressed', '#090909'), ('active', '#303030')],
                  foreground=[('active', 'white')])
        style.configure('Selected.TButton', background=accent, foreground='white', anchor='w',
                        bordercolor=accent, lightcolor=accent, darkcolor=accent)
        style.map('Selected.TButton', background=[('pressed', '#090909'), ('active', '#303030')],
                  foreground=[('!disabled', 'white')])
        style.configure('Chart.TButton', padding=(8, 7), background='white', bordercolor=edge)
        style.configure('ChartSelected.TButton', padding=(8, 7), background='white', bordercolor=accent,
                        lightcolor=accent, darkcolor=accent)
        self.tab_surfaces = []
        for fill in ('white', '#191919', '#F3F3F3'):
            surface = tk.PhotoImage(width=8, height=8, master=self)
            surface.put(fill, to=(0, 0, 8, 8))
            self.tab_surfaces.append(surface)
        base, selected, hover = self.tab_surfaces
        style.element_create('Plota.tab', 'image', base, ('selected', selected), ('active', hover),
                             border=2, sticky='nswe')
        style.layout('TNotebook.Tab', [('Plota.tab', {'sticky':'nswe', 'children': [
            ('Notebook.padding', {'sticky':'nswe', 'children': [('Notebook.focus',
                {'sticky':'nswe', 'children':[('Notebook.label', {'sticky':'nswe'})]})]})]})])
        style.configure('TNotebook', borderwidth=0, tabmargins=0)
        style.configure('TNotebook.Tab', padding=(16, 7), background='white', borderwidth=0)
        style.map('TNotebook.Tab', background=[('selected', accent), ('active', '#F3F3F3')],
                  foreground=[('selected', 'white')], bordercolor=[('focus', '#777777')])
        style.configure('TEntry', fieldbackground='white', bordercolor=edge, padding=4)
        style.configure('TCombobox', fieldbackground='white', background='white', bordercolor=edge, padding=4, arrowsize=12)
        style.map('TCombobox', fieldbackground=[('readonly', 'white')], selectbackground=[('readonly', 'white')],
                  selectforeground=[('readonly', ink)])
        style.configure('TSeparator', background=edge)
        style.map('Treeview', background=[('selected', '#242424')], foreground=[('selected', 'white')])
        self.option_add('*Listbox.selectBackground', '#242424')
        self.option_add('*Listbox.selectForeground', 'white')
        self.option_add('*Text.selectBackground', '#EAEAEA')
        self.option_add('*Text.selectForeground', '#161616')
        style.configure('Vertical.TScrollbar', background='#EBEBEB', troughcolor='white', arrowsize=9)
        self.editor = ttk.Frame(self)
        tools = ttk.Frame(self.editor, padding=(15, 5))
        tools.pack(fill='x')
        ttk.Label(tools, text='Plota', font=('Segoe UI Semibold', 15), foreground='#191919').pack(side='left', padx=(0, 24))
        for label, command in [('导入', self.import_dialog), ('打开', self.open_dialog), ('保存', self.save_dialog), ('导出', self.export_dialog)]:
            ttk.Button(tools, text=label, width=5, style='Accent.TButton' if label == '导出' else 'TButton', command=self.safe(command)).pack(side='left', padx=(0, 5))
        ttk.Button(tools, text='首页', width=5, command=self.show_home).pack(side='right', padx=(7, 0))
        ttk.Button(tools, text='演示', width=5, command=self.safe(self.load_demo)).pack(side='right')
        ttk.Separator(self.editor).pack(fill='x')
        self.status_var = tk.StringVar(value='就绪')
        ttk.Label(self.editor, textvariable=self.status_var, anchor='w', padding=(14, 5), foreground='#737373').pack(side='bottom', fill='x')
        split = ttk.Panedwindow(self.editor, orient='horizontal')
        split.pack(fill='both', expand=True)
        left = ttk.Frame(split, width=340)
        split.add(left, weight=0)
        self.notebook = ttk.Notebook(left)
        self.notebook.pack(fill='both', expand=True)
        data = self.scroll_tab('数据')
        panel = self.scroll_tab('图形')
        page = self.scroll_tab('页面')
        self.build_data(data)
        self.build_panel(panel)
        self.build_global(page)
        right = ttk.Frame(split, padding=(10, 4, 8, 0))
        split.add(right, weight=1)
        self.figure = Figure(figsize=(8, 6), dpi=100, facecolor='white')
        self.canvas = FigureCanvasTkAgg(self.figure, master=right)
        self._preview_fit_job = None
        for event_name in ('<Map>', '<Configure>'):
            self.canvas.get_tk_widget().bind(event_name, self._queue_preview_fit, add='+')
        self.toolbar = NavigationToolbar2Tk(self.canvas, right, pack_toolbar=False)
        self.toolbar.update()
        self.toolbar.configure(background='#ffffff')
        for child in self.toolbar.winfo_children():
            try:
                child.configure(background='#ffffff')
            except tk.TclError:
                pass
        self.toolbar.pack(side='bottom', fill='x')
        ttk.Button(self.toolbar, text='刷新', width=5, command=self.safe(self.refresh)).pack(side='right', padx=5)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        self.build_home()
        self.show_home()

    def build_home(self):
        self.home = tk.Canvas(self, bg='#ffffff', highlightthickness=0, takefocus=True)
        c = self.home
        for tag, callback in [('import', self.import_dialog), ('example', self.load_demo), ('profiles', self.open_profile_demo), ('open', self.open_dialog), ('resume', self._show_editor)]:
            c.tag_bind(tag, '<Button-1>', self.safe(lambda event, command=callback: command()))
            c.tag_bind(tag, '<Enter>', lambda event: c.configure(cursor='hand2'))
            c.tag_bind(tag, '<Leave>', lambda event: c.configure(cursor=''))
        self.home.bind('<Configure>', self._draw_home)
        self.home.bind('<Return>', self.safe(lambda event: self.import_dialog()))
        self.home.bind('<Button-1>', lambda event: self.home.focus_set())
        self.home_select = tk.Button(self.home, text='选择文件', command=self.safe(self.import_dialog), bg='#191919', fg='white', activebackground='#090909', activeforeground='white', padx=20, pady=4, highlightthickness=0, relief='flat', borderwidth=0, cursor='hand2', font=('Microsoft YaHei UI', 10, 'bold'))
        for widget in (self.home,self.home_select):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind('<<DropEnter>>',self.drop_position)
            widget.dnd_bind('<<DropPosition>>',self.drop_position)
            widget.dnd_bind('<<DropLeave>>',self.drop_leave)
            widget.dnd_bind('<<Drop>>',self.drop_files)

    def drop_position(self,event):
        bounds=self._drop_bounds
        x=float(event.x_root)-self.home.winfo_rootx()
        y=float(event.y_root)-self.home.winfo_rooty()
        inside=bool(bounds and bounds[0]<=x<=bounds[2] and bounds[1]<=y<=bounds[3])
        if inside!=self._drop_active:
            self._drop_active=inside
            self._draw_home()
        return COPY if inside else REFUSE_DROP

    def drop_leave(self,event=None):
        self._drop_active=False
        self._draw_home()

    def drop_files(self,event):
        self._drop_active=False
        try:
            paths=list(self.tk.splitlist(event.data))
            if not paths or any(not Path(p).is_file() for p in paths):
                raise ValueError('请拖入数据文件，不能拖入文件夹。')
            getattr(self, 'preview_import', self.import_paths)(paths)
            return COPY
        except Exception as exc:
            self.report_error(exc)
            return REFUSE_DROP

    def show_home(self):
        self.editor.pack_forget()
        self.home.pack(fill='both', expand=True)
        self.home.focus_set()
        self._draw_home()

    def _show_editor(self):
        self.home.pack_forget()
        self.editor.pack(fill='both', expand=True)
        self._queue_preview_fit()

    def _draw_home(self, event=None):
        c = self.home
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        middle = w / 2
        ink, muted = '#161616', '#5C5C5C'
        brand_y = max(110, h * .23)
        mark_x = middle - 96
        if self._brand_icon is not None:
            c.create_image(mark_x+17,brand_y,image=self._brand_icon)
        else:
            c.create_line(mark_x, brand_y - 17, mark_x, brand_y + 15, mark_x + 32, brand_y + 15, fill=ink, width=2)
            c.create_line(mark_x + 5, brand_y + 6, mark_x + 14, brand_y - 6, mark_x + 23, brand_y, mark_x + 33, brand_y - 13, fill=ink, width=2)
        c.create_text(middle + 25, brand_y, text='Plota', font=('Segoe UI', 25), fill=ink)
        card_w = min(760, w - 110)
        x0, x1 = middle - card_w / 2, middle + card_w / 2
        y0 = max(210, h * .36)
        y1 = y0 + 225
        self._drop_bounds=(x0,y0,x1,y1)
        radius = 17
        points = [x0 + radius, y0, x1 - radius, y0, x1, y0, x1, y0 + radius, x1, y1 - radius, x1, y1, x1 - radius, y1, x0 + radius, y1, x0, y1, x0, y1 - radius, x0, y0 + radius, x0, y0]
        c.create_polygon(points, smooth=True, splinesteps=24, fill='#F8F8F8' if self._drop_active else '#FFFFFF', outline='#191919' if self._drop_active else '#DBDBDB', width=1, tags='import')
        fy = y0 + 33
        c.create_line(middle - 17, fy, middle + 7, fy, middle + 18, fy + 11, middle + 18, fy + 44, middle - 17, fy + 44, middle - 17, fy, fill='#222222', width=1.4, tags='import')
        c.create_line(middle + 7, fy, middle + 7, fy + 11, middle + 18, fy + 11, fill='#222222', width=1.4, tags='import')
        for offset, length in [(22, 22), (29, 22), (36, 13)]:
            c.create_line(middle - 10, fy + offset, middle - 10 + length, fy + offset, fill='#808080', width=1, tags='import')
        c.create_text(middle, y0 + 109, text='拖入数据文件', font=('Microsoft YaHei UI', 15, 'bold'), fill=ink, tags='import')
        c.create_window(middle, y0 + 153, window=self.home_select)
        c.create_text(middle, y0 + 191, text='Excel  ·  文本  ·  JSON  ·  NumPy  ·  Parquet  ·  HDF5', font=('Segoe UI', 9), fill=muted, tags='import')
        for dx, text, tag in [(-108, '特色图示例', 'profiles'), (0, '时序示例', 'example'), (108, '打开项目', 'open')]:
            c.create_text(middle + dx, y1 + 45, text=text, font=('Microsoft YaHei UI', 10),
                          fill='#222222', tags=tag)
        if self.datasets:
            c.create_text(middle, y1 + 83, text='返回编辑', font=('Microsoft YaHei UI', 9), fill=muted, tags='resume')


    def open_profile_demo(self):
        self.open_from(RESOURCE / 'assets' / 'profile_demo' / 'project.json')

    def scroll_tab(self, title):
        shell = ttk.Frame(self.notebook)
        self.notebook.add(shell, text=title)
        canvas = tk.Canvas(shell, highlightthickness=0, bg='#ffffff', width=330)
        bar = ttk.Scrollbar(shell, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        frame = ttk.Frame(canvas, padding=(12, 10))
        window = canvas.create_window((0, 0), window=frame, anchor='nw')
        frame.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))
        def wheel(event):
            canvas.yview_scroll(int(-event.delta / 120), 'units')
        frame.bind('<Enter>', lambda e: canvas.bind_all('<MouseWheel>', wheel))
        frame.bind('<Leave>', lambda e: canvas.unbind_all('<MouseWheel>'))
        return frame

    def group(self, parent, text):
        shell = ttk.Frame(parent)
        shell.pack(fill='x', pady=(0, 11))
        if text:
            ttk.Label(shell, text=text, font=('Microsoft YaHei UI', 9, 'bold'), foreground='#262626').pack(anchor='w', pady=(0, 6))
        box = ttk.Frame(shell)
        box.pack(fill='x')
        box.columnconfigure(1, weight=1)
        return box

    def popup(self, title, width=370, height=700):
        window = tk.Toplevel(self)
        window.title(title)
        window.geometry(f'{width}x{min(height, self.winfo_screenheight() - 100)}')
        window.withdraw()
        window.transient(self)
        window.protocol('WM_DELETE_WINDOW', window.withdraw)
        return window

    def show_popup(self, window):
        window.deiconify()
        window.lift()

    def field(self, parent, row, text, default='', values=None, width=15):
        ttk.Label(parent, text=text).grid(row=row, column=0, sticky='w', padx=(0, 8), pady=3)
        var = tk.StringVar(value=str(default))
        widget = ttk.Combobox(parent, textvariable=var, values=values, width=width, state='readonly') if values else ttk.Entry(parent, textvariable=var, width=width)
        widget.grid(row=row, column=1, sticky='ew', pady=3)
        return var, widget

    def check(self, parent, row, text, default=False):
        var = tk.BooleanVar(value=default)
        ttk.Checkbutton(parent, text=text, variable=var).grid(row=row, column=0, columnspan=2, sticky='w', pady=3)
        return var

    def build_data(self, parent):
        self.import_options = self.popup('导入设置', height=250)
        import_content = ttk.Frame(self.import_options, padding=14)
        import_content.pack(fill='both', expand=True)
        opts = self.group(import_content, '导入设置')
        self.header_var, header_entry = self.field(opts, 0, '表头', 'auto', ['auto', 'none', '0', '1', '2', '3', '4', '5'])
        header_entry.configure(state='normal')
        self.skip_var, _ = self.field(opts, 1, '跳过行数', '0')
        self.delim_var, _ = self.field(opts, 2, '分隔符', 'auto', ['auto', ',', 'tab', 'whitespace', ';', '|'])
        self.encoding_var, _ = self.field(opts, 3, '编码', 'auto', ['auto', 'utf-8', 'utf-8-sig', 'gb18030', 'gbk', 'latin1'])
        gallery = self.group(parent, '图型')
        self.chart_images = {name: tk.PhotoImage(file=str(RESOURCE/'assets'/'chart_previews'/(kind+'.png')))
                             for name, kind in KINDS.items()}
        self.small_images = {name: image.subsample(2) for name, image in self.chart_images.items()}
        self.kind_var = tk.StringVar(value='折线')
        self.library = None
        self.selection_feedback_job = None
        self.kind_button = ttk.Button(gallery, compound='left', textvariable=self.kind_var,
                                      image=self.small_images['折线'], command=self.open_chart_library)
        self.kind_button.grid(row=0, column=0, sticky='ew', padx=(0, 6))
        gallery.columnconfigure(0, weight=1)
        gallery.columnconfigure(1, weight=0)
        ttk.Button(gallery, text='图型库', command=self.open_chart_library).grid(row=0, column=1)
        self.kind_hint = ttk.Label(gallery, wraplength=305, foreground='#565656', justify='left')
        self.kind_hint.grid(row=1, column=0, columnspan=2, sticky='w', pady=(6, 0))
        box = self.group(parent, '数据映射')
        self.dataset_var, self.dataset_combo = self.field(box, 0, '文件', '', [''])
        self.dataset_combo.bind('<<ComboboxSelected>>', self.safe(lambda e: self.dataset_changed()))
        self.info_var = tk.StringVar(value='未导入')
        ttk.Label(box, textvariable=self.info_var, foreground='#737373').grid(row=1, column=0, columnspan=2, sticky='w', pady=(2, 7))
        self.x_var, self.x_combo = self.field(box, 2, 'X', '', [''])
        self.x_combo.bind('<<ComboboxSelected>>',lambda e:self.update_y_choices())
        ttk.Label(box, text='Y · 多选').grid(row=3, column=0, sticky='nw', pady=4)
        self.y_list = tk.Listbox(box, selectmode='extended', height=4, exportselection=False, relief='flat', highlightthickness=1, highlightbackground='#E4E4E4', selectbackground='#242424', selectforeground='white', activestyle='dotbox', highlightcolor='#222222', font=('Segoe UI', 9))
        self.y_list.grid(row=3, column=1, sticky='ew', pady=3)
        self.x_fields = box.grid_slaves(row=2)
        self.y_fields = box.grid_slaves(row=3)
        self.x_caption = next(w for w in self.x_fields if isinstance(w, ttk.Label))
        self.y_caption = next(w for w in self.y_fields if isinstance(w, ttk.Label))
        self.extra_columns=ttk.Frame(box);self.extra_columns.grid(row=5,column=0,columnspan=2,sticky='ew')
        self.extra_columns.columnconfigure(1,weight=1)
        self.xerr_var,self.xerr_combo=self.field(self.extra_columns,0,'X 误差','',[''])
        self.yerr_var,self.yerr_combo=self.field(self.extra_columns,1,'Y 误差','',[''])
        self.size_var,self.size_combo=self.field(self.extra_columns,2,'大小列','',[''])
        self.update_kind_fields()
        ttk.Button(box, text='添加图层', style='Accent.TButton', command=self.safe(self.add_layers)).grid(row=6, column=0, columnspan=2, sticky='ew', pady=(7, 5))
        more = ttk.Frame(box)
        more.grid(row=7, column=0, columnspan=2, sticky='ew')
        for index, (text, callback) in enumerate([('数据表', self.show_data), ('详情', self.show_details), ('设置', lambda: self.show_popup(self.import_options)),('用法',self.show_plot_guide)]):
            more.columnconfigure(index, weight=1, uniform='actions')
            ttk.Button(more, text=text, width=5, command=self.safe(callback)).grid(row=0, column=index, sticky='ew', padx=(0, 3))
        layers = self.group(parent, '图层')
        self.layer_list = tk.Listbox(layers, height=4, exportselection=False, relief='flat', highlightthickness=1, highlightbackground='#E4E4E4', selectbackground='#242424', selectforeground='white', activestyle='dotbox', highlightcolor='#222222', font=('Segoe UI', 9))
        self.layer_list.grid(row=0, column=0, columnspan=2, sticky='ew')
        self.layer_list.bind('<<ListboxSelect>>', self.safe(lambda e: self.layer_changed()))
        self.style_window = self.popup('图层样式', width=390, height=840)
        self.layer_list.bind('<Double-Button-1>', lambda e: self.show_popup(self.style_window))
        ttk.Button(layers, text='样式', command=lambda: self.show_popup(self.style_window)).grid(row=1, column=0, sticky='ew', pady=7, padx=(0, 4))
        ttk.Button(layers, text='删除', command=self.safe(self.remove_layer)).grid(row=1, column=1, sticky='ew', pady=7)
        scroll=tk.Canvas(self.style_window,bg='white',highlightthickness=0)
        scroll.pack(side='left',fill='both',expand=True)
        scrollbar=ttk.Scrollbar(self.style_window,orient='vertical',command=scroll.yview);scrollbar.pack(side='right',fill='y')
        scroll.configure(yscrollcommand=scrollbar.set)
        content=ttk.Frame(scroll,padding=14);window=scroll.create_window((0,0),window=content,anchor='nw')
        content.bind('<Configure>',lambda e:scroll.configure(scrollregion=scroll.bbox('all')))
        scroll.bind('<Configure>',lambda e:scroll.itemconfigure(window,width=e.width))
        self.style_window.bind('<MouseWheel>',lambda e:scroll.yview_scroll(int(-e.delta/120),'units'))
        style = self.group(content, '图层样式')
        self.label_var, _ = self.field(style, 0, '图例')
        self.color_var, _ = self.field(style, 1, '颜色', '#2563eb')
        ttk.Button(style, text='选色', command=self.pick_color).grid(row=2, column=1, sticky='e')
        self.lw_var, _ = self.field(style, 3, '线宽', '1.5')
        self.ls_var, _ = self.field(style, 4, '线型', '-', ['-', '--', '-.', ':'])
        self.marker_var, _ = self.field(style, 5, '标记', '无', ['无', 'o', 's', '^', 'v', 'D', '.', 'x', '+'])
        self.ms_var, _ = self.field(style, 6, '标记大小', '4')
        self.fit_var, _ = self.field(style, 7, '拟合', '无拟合', list(FITS))
        self.cmap_var, _ = self.field(style, 8, '色图', 'viridis', ['viridis', 'plasma', 'inferno', 'magma', 'cividis', 'coolwarm', 'RdBu_r', 'Greys','图库渐变'])
        self.bins_var, _ = self.field(style, 9, '分箱 / 级数', '40')
        self.row_start_var, _ = self.field(style, 10, '起始行 / 0 基')
        self.row_end_var, _ = self.field(style, 11, '终止行 / 不含')
        self.col_start_var, _ = self.field(style, 12, '起始列 / 0 基')
        self.col_end_var, _ = self.field(style, 13, '终止列 / 不含')
        ttk.Label(style, text='矩阵范围留空 = 全部', foreground='#737373').grid(row=14, column=0, columnspan=2, sticky='w', pady=5)
        self.alpha_var,_=self.field(style,15,'透明度','0.8')
        self.barwidth_var,_=self.field(style,16,'柱宽比例','0.8')
        self.density_var=self.check(style,17,'直方图归一化为密度')
        ttk.Button(style, text='应用', command=self.safe(self.apply_layer)).grid(row=18, column=0, columnspan=2, sticky='ew', pady=7)

    def show_details(self):
        ds = self.selected_dataset()
        details = [ds.name, str(ds.source), f'{len(ds.frame):,} 行 × {len(ds.frame.columns)} 列']
        if ds.meta.get('time_formula'):
            details.append('Time_ps: ' + str(ds.meta['time_formula']))
        details.extend(str(w) for w in ds.meta.get('warnings', []))
        messagebox.showinfo('详情', '\n\n'.join(details), parent=self)

    def build_panel(self, parent):
        box = self.group(parent, '布局')
        self.rows_var, _ = self.field(box, 0, '行数', '1')
        self.cols_var, _ = self.field(box, 1, '列数', '1')
        self.panel_list = tk.Listbox(box, height=4, exportselection=False, relief='flat', highlightthickness=1, highlightbackground='#E4E4E4', selectbackground='#242424', selectforeground='white', activestyle='dotbox', highlightcolor='#222222', font=('Segoe UI', 9))
        self.panel_list.grid(row=2, column=0, columnspan=2, sticky='ew', pady=7)
        self.panel_list.bind('<<ListboxSelect>>', self.safe(lambda e: self.panel_changed()))
        buttons = ttk.Frame(box)
        buttons.grid(row=3, column=0, columnspan=2, sticky='ew')
        ttk.Button(buttons, text='添加子图', command=self.safe(self.add_panel)).pack(side='left', expand=True, fill='x', padx=(0, 5))
        ttk.Button(buttons, text='删除', command=self.safe(self.remove_panel)).pack(side='left', expand=True, fill='x')
        self.row_var, _ = self.field(box, 4, '起始行 / 1 基', '1')
        self.col_var, _ = self.field(box, 5, '起始列 / 1 基', '1')
        self.rowspan_var, _ = self.field(box, 6, '跨行数', '1')
        self.colspan_var, _ = self.field(box, 7, '跨列数', '1')
        box = self.group(parent, '坐标')
        self.title_var, _ = self.field(box, 0, '标题')
        self.xlabel_var, _ = self.field(box, 1, 'X 名称')
        self.ylabel_var, _ = self.field(box, 2, 'Y 名称')
        self.xlim_var, _ = self.field(box, 3, 'X 范围')
        self.ylim_var, _ = self.field(box, 4, 'Y 范围')
        self.clim_var, _ = self.field(box, 5, '色标范围')
        self.xlog_var = self.check(box, 6, 'X 对数')
        self.ylog_var = self.check(box, 7, 'Y 对数')
        self.grid_var = self.check(box, 8, '网格')
        self.legend_var = self.check(box, 9, '图例', True)
        self.letter_var = self.check(box, 10, '子图编号', True)
        self.sharex_var = self.check(box, 11, '共享 X')
        self.sharey_var = self.check(box, 12, '共享 Y')
        ttk.Button(box, text='应用', style='Accent.TButton', command=self.safe(self.apply_panel)).grid(row=13, column=0, columnspan=2, sticky='ew', pady=8)

    def build_global(self, parent):
        box = self.group(parent, '页面')
        self.ratio_var, _ = self.field(box, 0, '画布比例', '4:3', ['16:9','1:1','4:3','自定义'])
        self.width_var, _ = self.field(box, 1, '宽度 / mm', '180')
        self.height_var, self.height_entry = self.field(box, 2, '高度 / mm', '135')
        self.dpi_var, _ = self.field(box, 3, 'DPI', '300')
        self.font_var, _ = self.field(box, 4, '字体', '自动', ['自动', 'DejaVu Sans', 'Arial', 'Times New Roman', 'Microsoft YaHei', 'SimHei'])
        self.fontsize_var, _ = self.field(box, 5, '字号 / pt', '10')
        self.style_var, style_box = self.field(box, 6, '风格', 'Science', list(STYLE_NAMES))
        style_box.bind('<<ComboboxSelected>>',lambda e:setattr(self,'style_picked',True))
        self.scope_label=tk.StringVar(value='画布尺寸和 DPI 作用于整页')
        ttk.Label(box,textvariable=self.scope_label,wraplength=280,foreground='#555555').grid(row=9,columnspan=2,sticky='w',pady=4)
        self.palette_var=tk.StringVar(value='随风格')
        ttk.Label(box,text='配色').grid(row=7,column=0,sticky='w')
        ttk.Button(box,textvariable=self.palette_var,command=self.safe(self.open_palette_picker)).grid(row=7,column=1,sticky='ew',pady=3)
        ttk.Button(box, text='应用', style='Accent.TButton', command=self.safe(self.apply_global)).grid(row=8, column=0, columnspan=2, sticky='ew', pady=8)
        self.ratio_var.trace_add('write',self.update_ratio)
        self.width_var.trace_add('write',self.update_ratio)

    def update_ratio(self,*args):
        if self._syncing_global:
            return
        custom=self.ratio_var.get()=='自定义'
        self.height_entry.configure(state='normal' if custom else 'readonly')
        if not custom:
            try:
                _,height=dimensions_for_ratio(self.width_var.get(),self.height_var.get(),self.ratio_var.get())
                self.height_var.set(f'{height:.10g}')
            except ValueError:
                pass

    def open_chart_library(self):
        if self.library is not None and self.library.winfo_exists():
            self.library.lift()
            return
        self.library = ChartLibrary(self, self.chart_images, self.kind_var.get(), self.select_chart)

    def select_chart(self, name):
        self.kind_var.set(name)
        self.update_kind_fields()
        if self.selection_feedback_job is not None:
            self.after_cancel(self.selection_feedback_job)
        self.kind_button.focus_set()
        self.kind_button.configure(style='Picked.TButton')
        self.selection_feedback_job = self.after(90, self._settle_chart_selection)

    def _settle_chart_selection(self):
        self.kind_button.configure(style='Settling.TButton')
        self.selection_feedback_job = self.after(100, self._finish_chart_selection)

    def _finish_chart_selection(self):
        self.kind_button.configure(style='TButton')
        self.selection_feedback_job = None

    def update_kind_fields(self):
        kind=KINDS[self.kind_var.get()]
        if self.dataset_ids:
            self.update_y_choices()
        self.kind_button.configure(image=self.small_images[self.kind_var.get()])
        matrix = kind.startswith('matrix_') or kind == 'correlation'
        if kind in SAMPLE_KINDS:
            hint = '每列一组样本，可多选。'
        elif matrix:
            hint = '从当前文件读取矩阵。' if kind.startswith('matrix_') else '自动计算数值列之间的相关性。'
        else:
            hint = {
                'paired':'两列为两次测量，按行配对。',
                'strip':'选择组别和对应的观测值。',
                'mean_ci':'每组至少两个观测，计算均值与 95% 区间。',
                'stack_bar':'每行一个类别，多选组成列。',
                'stack_percent':'多选组成列，每行折算为 100%。',
                'stack_area':'按 X 排序，多选组成列。',
                'errorbar':'选择 X、Y，并指定至少一列误差。',
                'band':'选择 X、Y 和 Y 误差列。',
                'bubble':'选择 X、Y 和气泡大小列。',
                'forest':'选择效应值、研究名称与区间半宽。',
            }.get(kind, '选择 X 和 Y 列，可多选 Y。')
        self.kind_hint.configure(text=hint)
        samples = kind in SAMPLE_KINDS
        for field in self.x_fields:
            field.grid_remove() if samples or matrix else field.grid()
        for field in self.y_fields:
            field.grid_remove() if matrix else field.grid()
        group = kind in ('strip','mean_ci','stack_bar','stack_percent','bar','barh')
        self.x_caption.configure(text='分组列' if group else ('配对列 A' if kind == 'paired' else 'X'))
        self.y_caption.configure(text='样本列' if samples else ('配对列 B' if kind == 'paired' else 'Y · 多选'))
        visible={'errorbar':{0,1},'band':{1},'forest':{0},'bubble':{2},'bar':{1},'barh':{0}}.get(kind,set())
        if hasattr(self,'fit_var') and kind not in ('line','scatter'):self.fit_var.set('无拟合')
        for index,widget in enumerate(self.extra_columns.winfo_children()):
            if index//2 in visible:widget.grid()
            else:widget.grid_remove()

    def plot_guide(self):
        kind=KINDS[self.kind_var.get()]
        guides={
            'line':'X与Y为数值列。多选Y可增加多条曲线；支持线性/二次拟合。',
            'scatter':'X与Y为数值列；每行一个点，可添加线性/二次拟合。',
            'step':'X与Y为数值列，按输入顺序绘制中点阶梯。',
            'area':'X与Y为数值列，填充到零基线；不支持对数Y。',
            'bar':'X可为分类名称或数值，Y为数值；多个图层自动并排。Y误差列可选。',
            'barh':'X选择分类名称，Y选择条长数值；多个图层自动并排。X误差列可选。',
            'errorbar':'选择数值X/Y，再选择非负的X误差或Y误差列。区间是输入值±误差，不自动计算置信区间。',
            'band':'选择X/Y与非负Y误差列，按X排序绘制Y±误差的阴影；不是自动统计置信带。',
            'bubble':'X/Y为位置，大小列为非负值。气泡面积与大小列成正比；标记大小控制最大面积。',
            'hist':'仅使用Y样本列。分箱数在图层样式中设置，可勾选归一化密度。',
            'kde':'仅使用Y样本列。采用高斯核与Silverman经验带宽；至少两个不同值。',
            'ecdf':'仅使用Y样本列。排序后累计概率由1/n到1，不进行分箱或拟合。',
            'box':'每个Y图层是一组样本，显示中位数、四分位、1.5 IQR须线和离群点。',
            'violin':'每个Y图层是一组样本；采用Matplotlib核密度形状并显示中位数，至少两个不同值。',
            'paired':'两列分别为同一对象的两次测量；同一行配对，缺失配对跳过。',
            'strip':'选择分组列和观测值列。每个点代表一次观测，横向错开以显示重叠。',
            'mean_ci':'选择分组列和观测值列。每组至少两个独立观测，显示均值和双侧 95% t 置信区间。',
            'stack_bar':'每个类别一行，多选非负的组成列，按列顺序堆叠。',
            'stack_percent':'每个类别一行，多选非负组成列，每行总量须大于零。每根柱归一化至 100%。',
            'stack_area':'选择数值 X 和多个非负组成列；按 X 升序堆叠，每个 X 对应一行。',
            'raincloud':'每个 Y 列是一组观测值。上方为半密度曲线，下方每个点是一条观测。短线为四分位区间，白点为中位数。',
            'ridgeline':'每个 Y 列是一组观测值。所有组共用横轴，各组密度按自身峰高缩放，便于比较峰位与分布形态。',
            'forest':'X选择效应值，Y选择类别/研究名称，X误差列为非负半宽；无自动合并效应量。',
            'hexbin':'X/Y为二维数值样本。六边形颜色表示计数，分箱数控制网格密度。',
            'correlation':'自动读取当前数据集所有数值列，按每对列的共同有限行计算Pearson相关系数。常数列为缺失，不作显著性检验。',
            'matrix_heatmap':'数据区域直接视为等间距矩阵；行列范围0基且不含终止位置。',
            'matrix_contour':'等间距矩阵的填色等高线，不对散乱XYZ点自动插值。'}
        return guides[kind]

    def show_plot_guide(self):
        messagebox.showinfo(self.kind_var.get(), self.plot_guide(), parent=self)

    def open_palette_picker(self):
        if self._palette_picker is not None and self._palette_picker.winfo_exists():
            self._palette_picker.deiconify();self._palette_picker.lift();return
        self._palette_picker=PalettePicker(self,RESOURCE/'assets/gallery/palettes.json',self.safe(self.choose_palette))

    def choose_palette(self,entry,gradient=False):
        previous=copy.deepcopy(self.project)
        try:
            if entry is None:
                self.project.update(palette_colors=[],palette_gradient=[],palette_label='随风格',palette_source={},palette_sources={},default_cmap='viridis')
            else:
                colors=entry['colors']
                if len(colors)>12:
                    colors=[colors[round(i*(len(colors)-1)/7)] for i in range(8)]
                source={key:entry.get(key,'') for key in ('id','name','source','attribution','method','figure_license')}
                self.project.update(palette_label=(entry['group']+' · '+entry['id'].split('-')[-1])[:30],palette_source=source)
                self.project.setdefault('palette_sources',{})['continuous' if gradient else 'curves']=source
                if gradient:self.project.update(default_cmap='图库渐变',palette_gradient=entry['colors'])
                else:self.project['palette_colors']=colors
            for panel in self.project['panels']:
                for index,layer in enumerate(panel['layers']):
                    matrix=layer['kind'] in ('matrix_heatmap','matrix_contour','correlation','hexbin')
                    if gradient and matrix:
                        layer.update(cmap='图库渐变',cmap_colors=list(entry['colors']))
                    elif not gradient and not matrix:layer['color']=layer_style(self.project,index)['color']
                    elif entry is None and layer.get('cmap')=='图库渐变':
                        layer.update(cmap='viridis');layer.pop('cmap_colors',None)
            self.refresh()
        except Exception:
            self.project=previous;raise
        self.sync_global();self.sync_layers(self.layer_index)

    def selected_dataset(self):
        index = self.dataset_combo.current()
        if index < 0 or index >= len(self.dataset_ids):
            raise ValueError('请先导入并选择一个数据集。')
        return self.datasets[self.dataset_ids[index]]

    def import_paths(self, paths):
        header = self.header_var.get()
        if header not in ('auto', 'none'):
            header = int(header)
        delimiter = {'tab': '\t', 'whitespace': r'\s+'}.get(self.delim_var.get(), self.delim_var.get())
        loaded = []
        for path in paths:
            path = Path(path).resolve()
            if path.suffix.lower() == '.data':
                raise ValueError('不支持 LAMMPS .data，请选择热力学输出 .out 文件。')
            if not path.is_relative_to(RUNTIME.resolve()):
                imported = RUNTIME / 'imported' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                imported.mkdir(parents=True, exist_ok=True)
                local_path = imported / path.name
                shutil.copy2(path, local_path)
                path = local_path
            loaded.extend(load_file(path, header=header, skiprows=int(self.skip_var.get()), delimiter=delimiter, encoding=self.encoding_var.get()))
        for dataset in loaded:
            self.datasets[dataset.id] = dataset
        self.sync_datasets(loaded[0].id if loaded else None)
        if loaded:
            self._show_editor()
        warnings = [str(w) for ds in loaded for w in ds.meta.get('warnings', [])]
        self.status_var.set(f'{len(self.datasets)} 个数据集 · {len(self.project["panels"])} 幅图')
        return loaded

    def import_dialog(self):
        all_types=' '.join('*'+ext for ext in sorted(SUPPORTED_EXTENSIONS))
        paths = filedialog.askopenfilenames(parent=self, initialdir=str(BASE), title='导入数据（可多选）', filetypes=[('支持的数据',all_types),('Excel / ODS','*.xlsx *.xlsm *.xls *.ods'),('文本 / LAMMPS','*.csv *.txt *.tsv *.dat *.asc *.xy *.xvg *.out *.log'),('结构化数据','*.json *.jsonl *.ndjson *.npy *.npz *.parquet *.feather *.h5 *.hdf5'),('所有文件','*.*')])
        if paths:
            getattr(self, 'preview_import', self.import_paths)(paths)

    def sync_datasets(self, selected=None):
        self.dataset_ids = list(self.datasets)
        self.dataset_combo['values'] = [f'{i + 1}. {ds.name}' for i, ds in enumerate(self.datasets.values())]
        if self.dataset_ids:
            self.dataset_combo.current(self.dataset_ids.index(selected) if selected in self.dataset_ids else 0)
            self.dataset_changed()

    def dataset_changed(self):
        ds = self.selected_dataset()
        cols = [str(c) for c in ds.frame.columns]
        for combo in (self.xerr_combo,self.yerr_combo,self.size_combo):combo.configure(values=['']+cols)
        for var in (self.xerr_var,self.yerr_var,self.size_var):
            if var.get() not in cols:var.set('')
        self.x_combo['values'] = cols
        self.x_var.set('Time_ps' if 'Time_ps' in cols else (cols[0] if cols else ''))
        self.update_y_choices(['c_mobile_temp'])
        warning_count = len(ds.meta.get('warnings', []))
        self.info_var.set(f'{len(ds.frame):,} × {len(cols)}' + (f' · {warning_count} 条提示' if warning_count else ''))

    def update_y_choices(self,selected=None):
        if selected is None:selected=[self.y_list.get(i) for i in self.y_list.curselection()]
        ys=[str(c) for c in self.selected_dataset().frame.columns if str(c)!=self.x_var.get() or KINDS[self.kind_var.get()] in SAMPLE_KINDS]
        self.y_list.delete(0,'end')
        for name in ys:self.y_list.insert('end',name)
        indices=[ys.index(name) for name in selected if name in ys]
        for index in indices:self.y_list.selection_set(index)
        if ys and not indices:self.y_list.selection_set(0)

    def show_data(self):
        ds = self.selected_dataset()
        window = tk.Toplevel(self)
        window.title(ds.name + ' · 数据预览（前 100 行）')
        window.geometry('1020x480')
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill='both', expand=True)
        tree = ttk.Treeview(frame, columns=list(ds.frame.columns), show='headings')
        for col in ds.frame.columns:
            tree.heading(col, text=col)
            tree.column(col, width=125, stretch=False)
        for row in ds.frame.head(100).itertuples(index=False, name=None):
            tree.insert('', 'end', values=[f'{v:.7g}' if isinstance(v, float) else str(v) for v in row])
        y = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        x = ttk.Scrollbar(frame, orient='horizontal', command=tree.xview)
        tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        y.pack(side='right', fill='y')
        x.pack(side='bottom', fill='x')
        tree.pack(fill='both', expand=True)

    def add_layers(self):
        ds = self.selected_dataset()
        kind = KINDS[self.kind_var.get()]
        ys = [self.y_list.get(i) for i in self.y_list.curselection()]
        if kind.startswith('matrix_') or kind=='correlation':
            ys = ['']
        if not ys:
            raise ValueError('请至少选择一个 Y 列。')
        panel = self.project['panels'][self.panel_index]
        original = copy.deepcopy(panel['layers'])
        try:
            for y in ys:
                layer = new_layer(ds.id, self.x_var.get(), y)
                layer.update(kind=kind, **layer_style({**self.project,**panel.get('appearance',{})},len(panel['layers'])))
                if kind in ('matrix_heatmap','matrix_contour','correlation','hexbin'):
                    layer['cmap']=panel.get('appearance',{}).get('default_cmap',self.project.get('default_cmap','viridis'))
                layer.update(xerr=self.xerr_var.get(),yerr=self.yerr_var.get(),size=self.size_var.get())
                panel['layers'].append(layer)
            self.refresh()
        except Exception:
            panel['layers'] = original
            self.refresh()
            raise
        self.sync_layers(len(panel['layers']) - 1)

    def sync_layers(self, index=None):
        layers = self.project['panels'][self.panel_index]['layers']
        self.layer_list.delete(0, 'end')
        for i, layer in enumerate(layers):
            self.layer_list.insert('end', f'{i + 1}. {layer["label"] or "矩阵"}')
        self.layer_index = None
        if layers:
            index = min(index if index is not None else 0, len(layers) - 1)
            self.layer_list.selection_set(index)
            self.layer_changed()

    def layer_changed(self):
        selected = self.layer_list.curselection()
        if not selected:
            return
        self.layer_index = selected[0]
        layer = self.project['panels'][self.panel_index]['layers'][self.layer_index]
        self.kind_var.set(next(k for k, v in KINDS.items() if v == layer['kind']))
        if layer['dataset'] in self.dataset_ids:
            self.dataset_combo.current(self.dataset_ids.index(layer['dataset']))
            self.dataset_changed()
            self.x_var.set(layer['x'])
            self.update_y_choices([layer['y']])
        for var, key in [(self.label_var, 'label'), (self.color_var, 'color'), (self.lw_var, 'linewidth'), (self.ls_var, 'linestyle'), (self.ms_var, 'markersize'), (self.cmap_var, 'cmap'), (self.bins_var, 'bins')]:
            var.set(str(layer[key]))
        for key in ('row_start', 'row_end', 'col_start', 'col_end'):
            getattr(self, key + '_var').set('' if layer.get(key) is None else str(layer[key]))
        self.marker_var.set(layer['marker'] or '无')
        self.fit_var.set(next(k for k, v in FITS.items() if v == layer['fit']))
        self.kind_var.set(next(k for k, v in KINDS.items() if v == layer['kind']))
        self.xerr_var.set(layer.get('xerr',''));self.yerr_var.set(layer.get('yerr',''));self.size_var.set(layer.get('size',''))
        self.alpha_var.set(str(layer.get('alpha',.8)));self.barwidth_var.set(str(layer.get('width',.8)))
        self.density_var.set(bool(layer.get('density',False)))
        self.update_kind_fields()

    def pick_color(self):
        color = colorchooser.askcolor(color=self.color_var.get(), parent=self)[1]
        if color:
            self.color_var.set(color)

    def apply_layer(self):
        if self.layer_index is None:
            raise ValueError('请先选择图层。')
        layers = self.project['panels'][self.panel_index]['layers']
        previous = copy.deepcopy(layers[self.layer_index])
        updated = dict(previous, kind=KINDS[self.kind_var.get()], label=self.label_var.get(), color=self.color_var.get(), linewidth=float(self.lw_var.get()), linestyle=self.ls_var.get(), markersize=float(self.ms_var.get()), marker='' if self.marker_var.get() == '无' else self.marker_var.get(), fit=FITS[self.fit_var.get()], cmap=self.cmap_var.get(), bins=int(self.bins_var.get()))
        updated.update(xerr=self.xerr_var.get(),yerr=self.yerr_var.get(),size=self.size_var.get(),alpha=float(self.alpha_var.get()),width=float(self.barwidth_var.get()),density=bool(self.density_var.get()))
        for key in ('row_start', 'row_end', 'col_start', 'col_end'):
            value = getattr(self, key + '_var').get().strip()
            updated[key] = int(value) if value else None
        if updated['linewidth'] <= 0 or updated['markersize'] <= 0 or updated['bins'] < 2:
            raise ValueError('线宽、标记大小必须大于 0；等高线级数至少为 2。')
        layers[self.layer_index] = updated
        try:
            self.refresh()
        except Exception:
            layers[self.layer_index] = previous
            self.refresh()
            raise
        self.sync_layers(self.layer_index)

    def remove_layer(self):
        if self.layer_index is not None:
            self.project['panels'][self.panel_index]['layers'].pop(self.layer_index)
            self.sync_layers()
            self.refresh()

    def sync_global(self):
        self._syncing_global=True
        self.palette_var.set(self.project.get('palette_label','随风格'))
        self.style_var.set(next((label for label,value in STYLE_NAMES.items() if value==self.project.get('style','classic')), '经典'))
        for var, key in [(self.width_var, 'width_mm'), (self.height_var, 'height_mm'), (self.dpi_var, 'dpi'), (self.font_var, 'font'), (self.fontsize_var, 'fontsize'), (self.rows_var, 'rows'), (self.cols_var, 'cols')]:
            var.set(str(self.project[key]))
        ratio=ratio_for_dimensions(self.project['width_mm'],self.project['height_mm'])
        self.ratio_var.set('自定义' if ratio=='custom' else ratio)
        self._syncing_global=False
        self.update_ratio()

    def sync_panels(self):
        self.panel_list.delete(0, 'end')
        for i, panel in enumerate(self.project['panels']):
            self.panel_list.insert('end', f'({chr(97 + i)}) {panel["title"] or "未命名子图"} · {panel["row"] + 1},{panel["col"] + 1}')
        self.panel_index = min(self.panel_index, len(self.project['panels']) - 1)
        self.panel_list.selection_set(self.panel_index)
        self.panel_changed()

    def panel_changed(self):
        selected = self.panel_list.curselection()
        if selected:
            self.panel_index = selected[0]
        panel = self.project['panels'][self.panel_index]
        for var, key in [(self.rowspan_var, 'rowspan'), (self.colspan_var, 'colspan'), (self.title_var, 'title'), (self.xlabel_var, 'xlabel'), (self.ylabel_var, 'ylabel'), (self.xlim_var, 'xlim'), (self.ylim_var, 'ylim'), (self.clim_var, 'clim'), (self.xlog_var, 'xlog'), (self.ylog_var, 'ylog'), (self.grid_var, 'grid'), (self.legend_var, 'legend'), (self.letter_var, 'letter'), (self.sharex_var, 'sharex'), (self.sharey_var, 'sharey')]:
            var.set(panel[key])
        self.row_var.set(str(panel['row'] + 1))
        self.col_var.set(str(panel['col'] + 1))
        self.sync_layers()

    def add_panel(self):
        panel = new_panel()
        cols = max(1, int(self.cols_var.get()))
        occupied = {(r, c) for p in self.project['panels'] for r in range(p['row'], p['row'] + p['rowspan']) for c in range(p['col'], p['col'] + p['colspan'])}
        position = 0
        while divmod(position, cols) in occupied:
            position += 1
        panel['row'], panel['col'] = divmod(position, cols)
        self.project['panels'].append(panel)
        self.project['rows'] = max(self.project['rows'], panel['row'] + 1)
        self.project['cols'] = cols
        self.panel_index = len(self.project['panels']) - 1
        self.sync_global()
        self.sync_panels()
        self.refresh()

    def remove_panel(self):
        if len(self.project['panels']) == 1:
            raise ValueError('至少保留一个子图。')
        self.project['panels'].pop(self.panel_index)
        self.panel_index = max(0, self.panel_index - 1)
        self.sync_panels()
        self.refresh()

    def apply_panel(self):
        previous = copy.deepcopy(self.project)
        panel = self.project['panels'][self.panel_index]
        self.project.update(rows=int(self.rows_var.get()), cols=int(self.cols_var.get()))
        panel.update(row=int(self.row_var.get()) - 1, col=int(self.col_var.get()) - 1, rowspan=int(self.rowspan_var.get()), colspan=int(self.colspan_var.get()))
        for key in ('title', 'xlabel', 'ylabel', 'xlim', 'ylim', 'clim', 'xlog', 'ylog', 'grid', 'legend', 'letter', 'sharex', 'sharey'):
            panel[key] = getattr(self, key + '_var').get()
        try:
            self.refresh()
        except Exception:
            self.project = previous
            raise
        self.sync_panels()

    def apply_global(self):
        previous = copy.deepcopy(self.project)
        ratio='custom' if self.ratio_var.get()=='自定义' else self.ratio_var.get()
        width,height=dimensions_for_ratio(self.width_var.get(),self.height_var.get(),ratio)
        self.project.update(width_mm=width,height_mm=height,aspect_ratio=ratio,dpi=int(self.dpi_var.get()), font=self.font_var.get(), fontsize=float(self.fontsize_var.get()))
        self.project['style']=STYLE_NAMES[self.style_var.get()]
        if self.project['style'] != previous.get('style','classic'):
            for panel in self.project['panels']:
                for index,layer in enumerate(panel['layers']):
                    if layer['kind'] not in ('matrix_heatmap','matrix_contour','correlation','hexbin'):
                        layer.update(layer_style(self.project,index))
        try:
            self.refresh()
        except Exception:
            self.project = previous
            raise

        self.sync_layers(self.layer_index)

    def _queue_preview_fit(self, event=None):
        # TkAgg updates its device ratio on Map, which can arrive after the
        # first demo render. A packed widget need not receive Configure when
        # only its requested size changes, so synchronize after both events.
        if self._preview_fit_job is not None:
            self.after_cancel(self._preview_fit_job)
        self._preview_fit_job = self.after_idle(self._fit_preview)

    def _fit_preview(self):
        if self._preview_fit_job is not None:
            self.after_cancel(self._preview_fit_job)
        self._preview_fit_job = None
        widget = self.canvas.get_tk_widget()
        width, height = widget.winfo_width(), widget.winfo_height()
        if width <= 10 or height <= 10:
            return
        # Screen DPI is independent of publication/export DPI. Resize the
        # Tk photo buffer as well as Figure; changing Figure alone can leave
        # a larger renderer clipped by an older, smaller Tk backing image.
        self.figure._original_dpi = 100
        self.figure._set_dpi(100, forward=False)
        # TkAgg.resize already schedules a draw; a synchronous second draw blocks input.
        self.canvas.resize(SimpleNamespace(width=width, height=height))

    def destroy(self):
        feedback = getattr(self, 'selection_feedback_job', None)
        if feedback is not None:
            self.after_cancel(feedback)
        job = getattr(self, '_preview_fit_job', None)
        if job is not None:
            self.after_cancel(job)
        canvas = getattr(self, 'canvas', None)
        if canvas is not None and canvas._idle_draw_id is not None:
            canvas.get_tk_widget().after_cancel(canvas._idle_draw_id)
            canvas._idle_draw_id = None
        self._preview_fit_job = None
        super().destroy()

    def refresh(self):
        render_project(self.project, self.datasets, figure=self.figure)
        self._fit_preview()
        self._queue_preview_fit()
        layers = sum(len(p['layers']) for p in self.project['panels'])
        self.status_var.set(f'{len(self.datasets)} 个数据集 · {len(self.project["panels"])} 幅图')

    @staticmethod
    def check_output_path(path):
        path = Path(path).resolve()
        return path

    def save_to(self, path):
        path = self.check_output_path(path)
        save_project(self.project, self.datasets, path)
        self.status_var.set('已保存')

    def open_from(self, path):
        project, datasets = load_project(path)
        render_project(project, datasets)  # Validate before replacing current work.
        self.project, self.datasets = project, datasets
        self._show_editor()
        self.panel_index = 0
        self.sync_global()
        self.sync_datasets()
        self.sync_panels()
        self.refresh()
        self.status_var.set(f'{len(self.datasets)} 个数据集 · {len(self.project["panels"])} 幅图')

    def save_dialog(self):
        path = filedialog.asksaveasfilename(parent=self, initialdir=str(BASE), defaultextension='.json', filetypes=[('科研绘图项目', '*.json')])
        if path:
            self.save_to(path)

    def open_dialog(self):
        path = filedialog.askopenfilename(parent=self, initialdir=str(BASE), filetypes=[('科研绘图项目', '*.json')])
        if path:
            self.open_from(path)

    def export_dialog(self):
        parent = filedialog.askdirectory(parent=self, initialdir=str(BASE), title='选择导出包的父目录')
        if parent:
            target = Path(parent) / ('plot_bundle_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
            self.export_to(target)
            messagebox.showinfo('导出完成', '独立 Python、数据和图片已导出到：\n' + str(target), parent=self)

    def export_to(self, path):
        path = self.check_output_path(path)
        result = export_bundle(self.project, self.datasets, path)
        self.status_var.set('已导出复现包：' + str(result))
        return result

    def load_demo(self):
        path = RESOURCE / 'assets' / 'demo_thermo.out'
        if not path.exists():
            raise ValueError('演示 .out 文件尚未就绪：' + str(path))
        self.project = new_project()
        self.datasets = {}
        loaded = self.import_paths([str(path)])
        ds = max(loaded, key=lambda item: len(item.frame))
        cols = list(ds.frame.columns)
        x = 'Time_ps' if 'Time_ps' in cols else 'Step'
        specs = [
            ('Mobile temperature', 'Temperature / K', ['c_mobile_temp', 'Temp', 'temp']),
            ('Pressure evolution', 'Pressure / atm', ['Press', 'press', 'v_press']),
            ('Total energy', 'Energy / kcal mol$^{-1}$', ['TotEng', 'etotal', 'PotEng']),
            ('Hydrate center of mass', 'COM z / Angstrom', ['c_hydrate_com[3]', 'c_com[1]', 'c_mobile_com[1]', 'v_dx'])]
        self.project.update(rows=2, cols=2, width_mm=190, height_mm=145,aspect_ratio='custom',fontsize=9)
        self.project['panels'] = []
        numeric = [c for c in cols if c not in (x, 'Step')]
        for i, (title, ylabel, preferences) in enumerate(specs):
            y = next((c for c in preferences if c in cols), None)
            if y is None and i == 3:
                y = next((c for c in cols if 'com' in c.lower() or 'drift' in c.lower()), None)
            y = y or numeric[min(i, len(numeric) - 1)]
            panel = new_panel()
            panel.update(row=i // 2, col=i % 2, title=title, xlabel='Time / ps' if x == 'Time_ps' else 'Step', ylabel=ylabel, grid=True)
            layer = new_layer(ds.id, x, y)
            layer.update(label=y, **layer_style(self.project,i))
            panel['layers'] = [layer]
            self.project['panels'].append(panel)
        self.panel_index = 0
        self.sync_global()
        self.sync_panels()
        self.refresh()

    def smoke_gallery(self,directory,report):
        fixtures=directory/'fixtures'
        if not fixtures.is_dir():return
        previous=copy.deepcopy(self.project);datasets=self.datasets.copy()
        try:
            loaded=self.import_paths([str(p) for p in sorted(fixtures.iterdir()) if p.suffix.lower() in SUPPORTED_EXTENSIONS])
            report['formats']={}
            for ds in loaded:
                suffix=Path(ds.source).suffix.lower()
                report['formats'].setdefault(suffix,[]).append([len(ds.frame),len(ds.frame.columns)])
            assert set(report['formats'])==SUPPORTED_EXTENSIONS
            ds=next(item for item in loaded if Path(item.source).suffix.lower()=='.csv')
            palette=json.loads((RESOURCE/'assets/gallery/palettes.json').read_text(encoding='utf-8'))
            report['palette_catalog']=len(palette['records'])
            library=next(item for item in palette['records'] if item['id']=='seaborn-colorblind')
            continuous=next(item for item in palette['records'] if item['id']=='crameri-batlow')
            # This synthetic format fixture has a distinct label in every row.
            # Use repeated groups for the confidence interval smoke case.
            ds.frame['batch'] = [i // 5 for i in range(len(ds.frame))]
            report['plot_types']={}
            for kind in KINDS.values():
                self.project=new_project();self.project.update(width_mm=140,height_mm=100,aspect_ratio='custom',dpi=100)
                layer=new_layer(ds.id,'x','y');layer.update(kind=kind,xerr='err',yerr='err',size='size',bins=12)
                if kind in ('bar','barh','stack_bar','stack_percent'):layer['x']='group'
                if kind in ('strip','mean_ci'):layer['x']='batch'
                if kind=='forest':layer.update(x='y',y='group')
                if kind.startswith('matrix_'):layer['col_start']=1
                self.project['panels'][0]['layers']=[layer]
                self.panel_index=0;self.layer_index=0
                self.choose_palette(continuous if kind in ('matrix_heatmap','matrix_contour','hexbin','correlation') else library,
                                    kind in ('matrix_heatmap','matrix_contour','hexbin','correlation'))
                output=self.export_to(directory/('type_'+kind))
                report['plot_types'][kind]=str(output)
                self.update()
            report['actions'].append(f'import_{len(SUPPORTED_EXTENSIONS)}_formats_export_{len(KINDS)}_types_gallery_palettes')
        finally:
            self.project=previous;self.datasets=datasets;self.panel_index=0;self.layer_index=0
            self.sync_datasets();self.sync_global();self.sync_panels();self.refresh()

    def smoke(self, directory):
        directory = self.check_output_path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        report = {'actions': [], 'errors': []}
        try:
            report['tkdnd_version']=str(self.tk.call('package','present','tkdnd'))
            drop_samples=[]
            for name in ('拖入 文件一.csv','拖入 文件二.txt'):
                sample=directory/name
                sample.write_text('x,y\n0,1\n1,2\n',encoding='utf-8')
                drop_samples.append(str(sample))
            assert self.drop_files(SimpleNamespace(data=tk._join(drop_samples)))==COPY
            assert len(self.datasets)==2
            report['actions'].append('drop_two_unicode_space_paths')
            self.open_profile_demo()
            self.open_chart_library()
            self.library.show('特色分布')
            self.library.buttons['山脊图'].invoke()
            assert self.kind_var.get() == '山脊图' and len(self.chart_images) == len(KINDS)
            report['actions'].append('open_profile_demo_choose_ridgeline')
            self.load_demo()
            report['actions'].append('import_out_demo_2x2')
            self.color_var.set('#1d4ed8')
            self.lw_var.set('1.7')
            self.apply_layer()
            report['actions'].append('edit_layer_style')
            # Add and remove a real data layer through the same UI callbacks.
            self.kind_var.set('散点')
            self.add_layers()
            self.remove_layer()
            report['actions'].append('add_remove_layer')
            self.notebook.select(1)
            self.apply_panel()
            report['actions'].append('apply_layout')
            self.notebook.select(2)
            self.fontsize_var.set('9.5')
            self.apply_global()
            report['actions'].append('apply_page_style')
            self.smoke_gallery(directory,report)
            report['styles']={}
            for label,name in STYLE_NAMES.items():
                self.style_var.set(label)
                self.apply_global()
                assert self.project['style']==name
                style_bundle=self.export_to(directory/('style_'+name))
                report['styles'][name]=str(style_bundle)
                self.update()
            self.style_var.set('Science')
            self.apply_global()
            report['actions'].append('export_all_five_science_styles')
            preset_before=copy.deepcopy(self.project)
            report['ratios']={}
            from PIL import Image
            import xml.etree.ElementTree as ET
            for ratio in ('16:9','1:1','4:3'):
                self.ratio_var.set(ratio)
                self.apply_global()
                ratio_bundle=self.export_to(directory/('ratio_'+ratio.replace(':','_')))
                self.update()
                with Image.open(ratio_bundle/'figure.png') as exported:
                    pixels=list(exported.size)
                viewbox=[float(n) for n in ET.parse(ratio_bundle/'figure.svg').getroot().attrib['viewBox'].split()]
                expected=float(ratio.split(':')[0])/float(ratio.split(':')[1])
                assert abs(viewbox[2]/viewbox[3]-expected)<1e-7
                assert abs(pixels[0]-pixels[1]*expected)<=expected+1
                report['ratios'][ratio]={'width_mm':self.project['width_mm'],'height_mm':self.project['height_mm'],'png_pixels':pixels,'svg_ratio':viewbox[2]/viewbox[3]}
            self.project=preset_before
            self.sync_global()
            self.refresh()
            report['actions'].append('export_all_three_canvas_ratios')
            bundle = self.export_to(directory / ('bundle_' + datetime.now().strftime('%H%M%S_%f')))
            report['bundle'] = str(bundle)
            report['actions'].append('export_independent_python_and_figures')
            project_path = directory / ('gui_project_' + datetime.now().strftime('%H%M%S_%f') + '.json')
            self.save_to(project_path)
            self.open_from(project_path)
            report['actions'].append('save_reload_project')
            self.notebook.select(0)
            self.update_idletasks()
            self.update()
            report['datasets'] = len(self.datasets)
            report['panels'] = len(self.project['panels'])
            report['layers'] = sum(len(p['layers']) for p in self.project['panels'])
            report['canvas_size'] = [self.canvas.get_tk_widget().winfo_width(), self.canvas.get_tk_widget().winfo_height()]
            self.lift()
            self.focus_force()
            if sys.platform == 'win32':
                ctypes.windll.user32.SetCursorPos(self.winfo_rootx() + self.winfo_width() - 60, self.winfo_rooty() + 35)
            def capture():
                try:
                    from PIL import ImageGrab
                    self.update()
                    bbox = (self.winfo_rootx(), self.winfo_rooty(), self.winfo_rootx() + self.winfo_width(), self.winfo_rooty() + self.winfo_height())
                    ImageGrab.grab(bbox=bbox, all_screens=True).save(directory / 'desktop_smoke.png')
                    report['screenshot'] = str(directory / 'desktop_smoke.png')
                except Exception as exc:
                    report['errors'].append(str(exc))
                report['passed'] = not report['errors']
                (directory / 'gui_qa.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
                self.destroy()
            self.after(1500, capture)
        except Exception as exc:
            report['errors'].append(str(exc))
            report['traceback'] = traceback.format_exc()
            report['passed'] = False
            (directory / 'gui_qa.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            self.destroy()


def main():
    parser = argparse.ArgumentParser(description='Plota')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--smoke', type=Path)
    args = parser.parse_args()
    app = App()
    if args.smoke:
        app.after(400, lambda: app.smoke(args.smoke))
    elif args.demo:
        app.after(200, app.safe(app.load_demo))
    app.mainloop()


if __name__ == '__main__':
    main()

