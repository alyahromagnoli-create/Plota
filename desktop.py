"""Plota 10 · 三种视图共用项目、数据和撤销栈。"""
from studio import *
from matplotlib.patches import Rectangle
from matplotlib.colors import to_hex
from matplotlib.backend_bases import MouseEvent
from pathlib import Path
import math

BLACK='#18191b'
GREY='#6b7078'
EDGE='#e2e4e6'
FONT='Microsoft YaHei UI'

def band(master,**kw):
    return tk.Frame(master,bg='white',**kw)

def label(master,text,bold=False,size=9,**kw):
    return tk.Label(master,text=text,font=(FONT,size,'bold' if bold else 'normal'),bg='white',fg=BLACK if bold else '#373a40',anchor='w',**kw)

def button(master,name,command,active=False):
    return tk.Button(master,text=name,command=master.winfo_toplevel().safe(command),relief='flat',bd=0,cursor='hand2',font=(FONT,9),padx=7,pady=4,bg=BLACK if active else 'white',fg='white' if active else BLACK,activebackground='#dedfe1',activeforeground=BLACK,highlightthickness=0)
def rule(master):
    tk.Frame(master,bg=EDGE,height=1).pack(fill='x',pady=4)

class Desktop(Studio):
    def __init__(self):
        self.repair_job=None;self.ready=False;self.view=0;self.detail=False;self.focused=False
        self.track=None;self.table_key=None;self.page=0;self.shapes=[]
        self.sizes=[240,252,374,373];self.visible=[True,True]
        self.pref=RUNTIME/'workspace10.json'
        super().__init__()
        menu=self.nametowidget(self.cget('menu'))
        menu.add_command(label='操作指南  F12',command=self.safe(self.guide))
        self.bind('<F12>',self.safe(lambda e:self.guide()))
        self.layout()
        self.ready=True
        try:
            pref=json.loads(self.pref.read_text('utf8'))
            if len(pref['sizes'])==4:
                self.sizes=[int(n) if 150<=int(n)<=540 else default for n,default in zip(pref['sizes'],self.sizes)]
            if pref['view'] in (0,1,2):self.view=pref['view']
        except (OSError,ValueError,KeyError,TypeError):pass
        self._show_editor();self.switch(self.view,False)
        for j in range(3):self.bind('<F'+str(j+1)+'>',self.safe(lambda e,n=j:self.switch(n)))
        self.bind('<Escape>',lambda e:self.switch(0) if e.widget.winfo_toplevel()==self else None)
        self.canvas.mpl_connect('button_press_event',self.safe(self.double))
        self.after(220,self.widths)
    def caption(self):
        self.title('Plota 10.3   /   '+(self.path.stem if self.path else '未命名项目')+('  *' if self.last!=self.saved else ''))
    def guide(self):
        import webbrowser
        guide=RESOURCE/'guide.html'
        if not guide.exists():raise ValueError('找不到操作指南。')
        if not webbrowser.open(guide.resolve().as_uri()):raise ValueError('请使用浏览器打开操作指南。')
    def layout(self):
        self.left=self.notebook.master;self.split=self.left.master
        self.center=self.toolbar.master
        self.paper=self.canvas.get_tk_widget()
        top=self.editor.winfo_children()[0]
        for child in top.winfo_children():child.pack_forget()
        label(top,'Plota',True,16).pack(side='left',padx=(0,14))
        for title,fn in [('导入',self.import_dialog),('打开',self.open_dialog),('保存',self.save_dialog),('撤销',lambda:self.travel(False)),('重做',lambda:self.travel(True))]:
            button(top,title,fn).pack(side='left')
        for title,fn in [('导出',self.export_dialog),('批量绘图',self.batch),('首页',self.show_home),('演示',self.load_demo)]:
            button(top,title,fn,title=='导出').pack(side='right',padx=2)
        modes=band(top);modes.pack(expand=True)
        self.buttons=[]
        for j,title in enumerate(['多图编辑  F1','专注画布  F2','数据对照  F3']):
            b=button(modes,title,lambda n=j:self.switch(n));b.pack(side='left',padx=1)
            self.buttons.append(b)
        self.nav=band(self.split,width=210);self.nav.pack_propagate(False)
        self.props=band(self.split,width=254);self.props.pack_propagate(False)
        self.tablepane=band(self.split,width=350);self.tablepane.pack_propagate(False)
        self.tree_layout();self.table_layout()
        self.panelbar=band(self.center);self.panelbar.pack(side='bottom',fill='x',before=self.toolbar)
        self.strip=band(self.center)
        self.toolbar.pack_forget()
        self.tools=band(self.center);self.tools.pack(side='top',before=self.paper,fill='x',pady=(0,4))
        for name,fn in [('侧栏',self.toggle_side),('添加图层',lambda:self.settings(0)),('参考线',lambda:self.mark('y',None)),('峰值',self.peak),('局部放大',self.zoom),('导航',self.navigation)]:
            button(self.tools,name,fn).pack(side='left')
        self.propbtn=button(self.tools,'属性',self.toggle_props);self.propbtn.pack(side='right')
        self.single=button(self.tools,'单图',self.toggle_focus);self.single.pack(side='right')
        self.paper.configure(highlightthickness=1,highlightbackground=EDGE)
        self.paper.drop_target_register(DND_FILES);self.paper.dnd_bind('<<Drop>>',self.drop_files)
        self.blank=band(self.center)
        label(self.blank,'从一组数据开始',True,16).pack(anchor='center',pady=6)
        self.hint=label(self.blank,'拖入文件，或打开已有项目');self.hint.pack(anchor='center',pady=6)
        self.start=band(self.blank);self.start.pack(pady=10)
        for title,fn in [('导入数据',self.import_dialog),('打开项目',self.open_dialog),('试用示例',self.load_demo)]:
            button(self.start,title,fn,title=='导入数据').pack(side='left',padx=3)
        for w in (self.blank,self.hint,self.start):
            w.drop_target_register(DND_FILES);w.dnd_bind('<<Drop>>',self.drop_files)
        self.back=button(self.left,'‹  返回项目资源',self.back_to_tree)
        self.back.pack(before=self.notebook,fill='x')
        self.quick={}
        self.make_controls(self.props,True);self.make_controls(self.strip,False)
        self.split.bind('<ButtonRelease-1>',lambda e:self.after_idle(self.finish_drag))
        self.split.bind('<Configure>',lambda e:self.after_idle(self.widths))
        self.center.bind('<Unmap>',lambda e:self.defer_widths() if self.ready and self.split.winfo_ismapped() else None)
    def navigation(self):
        if self.toolbar.winfo_manager():
            if self.toolbar.mode:
                if 'zoom' in str(self.toolbar.mode):self.toolbar.zoom()
                else:self.toolbar.pan()
            self.toolbar.pack_forget()
        else:self.toolbar.pack(side='bottom',fill='x',before=self.paper)
    def finish_drag(self):
        self.remember_widths()
        self.defer_widths()
    def defer_widths(self):
        if self.repair_job is not None:self.after_cancel(self.repair_job)
        self.repair_job=self.after(35,self.settle_widths)
    def settle_widths(self):
        self.repair_job=None
        self.widths()
        self._queue_preview_fit()
    def remember_widths(self):
        if not self.ready:return
        for i,w in enumerate((self.nav,self.props,self.tablepane,self.left)):
            if self.repair_job is None and self.center.winfo_ismapped() and self.center.winfo_width()>400 and w.winfo_ismapped() and 150<=w.winfo_width()<=540:
                self.sizes[i]=w.winfo_width()
    def widths(self):
        if not self.ready:return
        w=self.split.winfo_width()
        if w<500:return
        panes=self.split.panes()
        left=0
        if panes[0]!=str(self.center):
            n=3 if self.detail else 2 if self.view==2 else 0
            left=min(max(180,self.sizes[n]),int(w*.34))
        # Tk 会在重插面板时保留旧分隔位置，先给中栏腾出空间再定位左栏。
        right=max(left+min(570,int(w*.45)),w-6-min(440,max(224,self.sizes[1])))
        if panes[-1]==str(self.props):self.split.sashpos(len(panes)-2,right)
        if left:self.split.sashpos(0,left)
        if panes[-1]==str(self.props):self.split.sashpos(len(panes)-2,right)
    def arrange(self):
        for name in list(self.split.panes()):
            if name!=str(self.center):self.split.forget(name)
        if self.detail or self.visible[0]:
            self.split.insert(0,self.left if self.detail else self.tablepane if self.view==2 else self.nav,weight=0)
        if self.visible[1]:
            self.split.add(self.props,weight=0);self.strip.pack_forget()
        elif not self.strip.winfo_manager():
            self.strip.pack(side='bottom',before=self.paper,fill='x',pady=5)
        self.single.config(text='多图' if self.focused else '单图')
        self.propbtn.config(bg='#eeeeef' if self.visible[1] else 'white')
        self.split.update_idletasks()
        self.widths()
        self.defer_widths();self._queue_preview_fit()
    def switch(self,n,save=True):
        if save:self.remember_widths()
        self.view=n;self.detail=False;self.focused=n!=0;self.visible=[n!=1,n==0]
        self.home.pack_forget();self.editor.pack(fill='both',expand=True)
        for j,b in enumerate(self.buttons):b.config(bg=BLACK if n==j else 'white',fg='white' if n==j else BLACK)
        self.arrange();self.display()
        self.status_var.set(['点选子图编辑属性  ·  双击曲线打开样式  ·  双击空白切换单图','单图预览  ·  下方调节曲线  ·  导出保留完整项目布局','点击折线、散点或表格行定位数据  ·  翻页查看全部数据'][n])
    def settings(self,n):
        self.detail=True;self.notebook.select(n);self.arrange()
    def back_to_tree(self):
        self.detail=False;self.visible[0]=True;self.arrange();self.sync_ui()
    def toggle_side(self):
        self.remember_widths()
        if self.detail:self.back_to_tree();return
        self.visible[0]=not self.visible[0];self.arrange()
    def toggle_props(self):
        self.remember_widths();self.visible[1]=not self.visible[1];self.arrange()
    def toggle_focus(self):
        self.focused=not self.focused;self.arrange();self.display()
    def close(self):
        self.remember_widths()
        try:self.pref.write_text(json.dumps(dict(view=self.view,sizes=self.sizes)),'utf8')
        except OSError:pass
        super().close()

    def panel_appearance(self):
        return {**self.project,**self.panel.get('appearance',{})}

    def sync_look(self):
        if not 0<=self.panel_index<len(self.project['panels']):return
        look=self.panel_appearance()
        self.style_var.set(next(name for name,v in STYLE_NAMES.items() if v==look.get('style','classic')))
        self.palette_var.set(look.get('palette_label','随风格'))
        self.font_var.set(look.get('font','自动'));self.fontsize_var.set(str(look['fontsize']))
        if hasattr(self,'scope_label'):self.scope_label.set('当前子图  '+chr(97+self.panel_index)+'   ·   风格与配色可单独设置')

    def sync_global(self):
        super().sync_global()
        self.sync_look()

    def ask_scope(self,what):
        if len(self.project['panels'])==1:return True
        i=chr(97+self.panel_index)
        parent=self._palette_picker
        if parent is None or not parent.winfo_exists() or not parent.winfo_viewable():parent=self
        return messagebox.askyesnocancel('应用范围 · '+what,'是否应用到全部子图？\n\n是    应用到所有子图\n否    只应用到当前子图 '+i+'\n取消    保持原设置',parent=parent,default=messagebox.NO)

    def update_look(self,draft,values,every):
        # 仅清除本次修改的字段，保留其他子图的独立设置。
        if every:draft.update(copy.deepcopy(values))
        targets=draft['panels'] if every else [draft['panels'][self.panel_index]]
        for p in targets:
            if every:
                look=p.get('appearance',{})
                for key in values:look.pop(key,None)
                if not look:p.pop('appearance',None)
            else:p.setdefault('appearance',{}).update(copy.deepcopy(values))
        return targets

    def commit_look(self,draft):
        render_project(draft,self.datasets)
        old=self.project
        try:
            self.project=draft;self.refresh()
        except Exception:
            self.project=old;self.display();raise
        self.sync_global();self.sync_layers(self.layer_index)

    def apply_global(self):
        draft=copy.deepcopy(self.project)
        ratio='custom' if self.ratio_var.get()=='自定义' else self.ratio_var.get()
        width,height=dimensions_for_ratio(self.width_var.get(),self.height_var.get(),ratio)
        draft.update(width_mm=width,height_mm=height,aspect_ratio=ratio,dpi=int(self.dpi_var.get()))
        old=self.panel_appearance()
        values=dict(style=STYLE_NAMES[self.style_var.get()],font=self.font_var.get(),fontsize=float(self.fontsize_var.get()))
        delta={k:v for k,v in values.items() if old.get(k)!=v}
        if getattr(self,'style_picked',False):delta['style']=values['style']
        self.style_picked=False
        if delta:
            every=self.ask_scope('风格与字体')
            if every is None:self.sync_global();return
            # 手动选择另一种风格时恢复对应线条色，避免旧图库覆盖新预设。
            if 'style' in delta:
                delta.update(palette_colors=[],palette_label='随风格')
            targets=self.update_look(draft,delta,every)
            if 'style' in delta:
                for p in targets:
                    look={**draft,**p.get('appearance',{})}
                    for j,l in enumerate(p['layers']):
                        if l['kind'] not in ('matrix_heatmap','matrix_contour','correlation','hexbin'):
                            l.update(layer_style(look,j))
        self.commit_look(draft)

    def choose_palette(self,entry,gradient=False):
        every=self.ask_scope('连续色图' if gradient else '配色')
        if every is None:return
        draft=copy.deepcopy(self.project)
        if entry is None:
            delta=dict(palette_colors=[],palette_gradient=[],palette_label='随风格',palette_source={},palette_sources={},default_cmap='viridis')
        else:
            colors=list(entry['colors'])
            source={k:entry.get(k,'') for k in ('id','name','source','attribution','method','figure_license')}
            delta=dict(palette_label=(entry['group']+' · '+entry['id'].split('-')[-1])[:30],palette_source=source)
            if gradient:delta.update(default_cmap='图库渐变',palette_gradient=colors)
            else:delta['palette_colors']=colors if len(colors)<=12 else [colors[round(i*(len(colors)-1)/7)] for i in range(8)]
            key='continuous' if gradient else 'curves'
            if every:
                draft.setdefault('palette_sources',{})[key]=source
                for p in draft['panels']:
                    if 'palette_sources' in p.get('appearance',{}):p['appearance']['palette_sources'][key]=source
            else:
                delta['palette_sources']={**self.panel_appearance().get('palette_sources',{}),key:source}
        for p in self.update_look(draft,delta,every):
            look={**draft,**p.get('appearance',{})}
            for j,l in enumerate(p['layers']):
                matrix=l['kind'] in ('matrix_heatmap','matrix_contour','correlation','hexbin')
                if entry is None and l.get('cmap')=='图库渐变':
                    l.update(cmap='viridis');l.pop('cmap_colors',None)
                if gradient and matrix:l.update(cmap='图库渐变',cmap_colors=list(entry['colors']))
                elif not gradient and not matrix:l['color']=layer_style(look,j)['color']
        self.commit_look(draft)

    def edit_appearance(self,i):
        self.select(i);self.settings(2);self.sync_look()


    def replace_data(self,i):
        self.select(i)
        w=tk.Toplevel(self);w.safe=self.safe;w.title('替换子图数据   /   '+chr(97+i));w.transient(self)
        w.geometry(f'{min(1020,self.winfo_screenwidth()-80)}x{min(520,self.winfo_screenheight()-120)}')
        pool=dict(self.datasets);layers=self.panel['layers'];rows=[]
        header=band(w);header.pack(fill='x',padx=16,pady=12)
        label(header,'替换数据',True,13).pack(side='left')
        bottom=band(w);bottom.pack(side='bottom',fill='x',padx=16,pady=12)
        msg=tk.StringVar(value='同名列自动匹配。更换列名时请检查单位、图例和坐标范围。')
        ttk.Label(bottom,textvariable=msg,wraplength=580).pack(side='left')
        container=band(w);container.pack(fill='both',expand=True,padx=14)
        canvas=tk.Canvas(container,bg='white',highlightthickness=0)
        for axis,side,orient in [('x','bottom','horizontal'),('y','right','vertical')]:
            sb=ttk.Scrollbar(container,orient=orient,command=getattr(canvas,axis+'view'));sb.pack(side=side,fill=axis)
            canvas.configure(**{axis+'scrollcommand':sb.set})
        canvas.pack(fill='both',expand=True)
        grid=band(canvas);canvas.create_window((0,0),window=grid,anchor='nw')
        grid.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        def names():return [f'{n+1}. {ds.name}' for n,ds in enumerate(pool.values())]
        def combo(parent,size,vals=()):return ttk.Combobox(parent,state='readonly',width=size,values=vals)
        common=combo(header,28,names());common.pack(side='left',padx=18)
        common.set('统一选择数据集')
        def reload_row(n,idx):
            dsbox,fields=rows[n];dsbox.configure(values=names());dsbox.current(idx)
            cols=list(pool[list(pool)[idx]].frame.columns)
            for k,box in fields.items():
                match=box.get() or layers[n].get(k,'')
                box.configure(values=cols)
                box.set(match if match in cols else '')
        def choose_all(idx):
            common.configure(values=names());common.current(idx)
            for n in range(len(rows)):reload_row(n,idx)
        common.bind('<<ComboboxSelected>>',lambda e:choose_all(common.current()))
        def import_file():
            path=filedialog.askopenfilename(parent=w,title='导入替换数据',filetypes=[('支持的数据',' '.join('*'+s for s in sorted(SUPPORTED_EXTENSIONS))),('所有文件','*.*')])
            if not path:return
            w.grab_release()
            try:added=self.preview([path])
            finally:w.lift();w.grab_set()
            if added:
                index=len(pool);pool.update({d.id:d for d in added});choose_all(index)
        button(header,'从文件导入…',import_file).pack(side='left')
        fieldspec=[('x','X 列'),('y','Y 列'),('xerr','X 误差'),('yerr','Y 误差'),('size','大小列')]
        for j,t in enumerate(['图层','数据集']):label(grid,t,True).grid(row=0,column=j,sticky='w',padx=6)
        for n,l in enumerate(layers):
            label(grid,f"{n+1}. "+(l['label'] or l['kind'])[:15]).grid(row=n+1,column=0,sticky='w',padx=6,pady=8)
            dsbox=combo(grid,24);dsbox.grid(row=n+1,column=1,padx=5)
            fields={};rows.append((dsbox,fields))
            for j,(k,t) in enumerate(fieldspec,2):
                if l['kind'] in ('matrix_heatmap','matrix_contour','correlation'):continue
                if k=='x' and l['kind'] in SAMPLE_KINDS:continue
                if k in ('xerr','yerr','size') and not l.get(k):continue
                if n==0 or not grid.grid_slaves(row=0,column=j):label(grid,t,True).grid(row=0,column=j,sticky='w',padx=6)
                box=combo(grid,15);box.grid(row=n+1,column=j,padx=5);fields[k]=box
            reload_row(n,list(pool).index(l['dataset']))
            dsbox.bind('<<ComboboxSelected>>',lambda e,r=n:reload_row(r,e.widget.current()))
        def apply():
            try:
                mapped=[]
                for n,(dsbox,fields) in enumerate(rows):
                    mapping={k:box.get() for k,box in fields.items()}
                    if not all(mapping.values()):raise ValueError(f'请补全第 {n+1} 个图层的列名。')
                    mapped.append(dict(dataset=list(pool)[dsbox.current()],**mapping))
                self.commit_mapping(i,mapped,pool)
            except Exception as exc:msg.set(str(exc));return
            w.destroy()
        button(bottom,'应用替换',apply,True).pack(side='right')
        button(bottom,'取消',w.destroy).pack(side='right',padx=8)
        w.grab_set()
    def commit_mapping(self,index,mapped,pool):
        draft=copy.deepcopy(self.project);datasets=self.datasets.copy()
        for l,values in zip(draft['panels'][index]['layers'],mapped,strict=True):
            l.update(values);key=l['dataset'];datasets[key]=pool[key]
        render_project(draft,datasets)
        self.track=None;self.project=draft;self.datasets=datasets;self.panel_index=index
        self.sync_datasets();self.sync_panels();self.refresh()
        self.status_var.set('已替换子图 '+chr(97+index)+' 的数据，保留原样式与参数  ·  Ctrl+Z 撤销')


    def quick_panel(self,source=None):
        panels=self.project['panels']
        if len(panels)>=26:raise ValueError('已达到 26 幅子图上限。')
        new=new_panel() if source is None else copy.deepcopy(panels[source])
        draft=copy.deepcopy(self.project)
        items=draft['panels']
        if any(p['rowspan']!=1 or p['colspan']!=1 for p in items):
            # 手动跨行或跨列时保留原有图形的位置，先填空位，必要时扩展。
            used={(r,c) for p in items for r in range(p['row'],p['row']+p['rowspan']) for c in range(p['col'],p['col']+p['colspan'])}
            h,w=new['rowspan'],new['colspan']
            # 优先使用现有空位，放不下时选择扩展面积最小的位置。
            options=[]
            for r in range(11-h):
                for c in range(11-w):
                    if not any((r+dy,c+dx) in used for dy in range(h) for dx in range(w)):
                        height=max(draft['rows'],r+h);width=max(draft['cols'],c+w)
                        options.append((height*width,r,c,height,width))
            if not options:raise ValueError('没有足够空位保留当前跨度，请调整布局后再试。')
            _,new['row'],new['col'],draft['rows'],draft['cols']=min(options)
            items.append(new)
        else:
            items.append(new)
            cols=math.ceil(math.sqrt(len(items)))
            draft.update(rows=math.ceil(len(items)/cols),cols=cols)
            for i,p in enumerate(items):p['row'],p['col']=divmod(i,cols)
        render_project(draft,self.datasets)
        self.project=draft;self.panel_index=len(items)-1;self.track=None
        self.sync_global();self.sync_panels();self.switch(0);self.record()
        self.status_var.set(f"已新建子图 {chr(97+self.panel_index)}   ·   {draft['rows']} 行 × {draft['cols']} 列   ·   点击「添加图层」为新图选择数据")
        if source is not None:
            self.status_var.set(f'已复制子图 {chr(97+source)} → {chr(97+self.panel_index)}   ·   右键副本选择「替换数据」')
    def tree_layout(self):
        style=ttk.Style(self)
        style.configure('Nav.Treeview',rowheight=31,borderwidth=0,background='white',fieldbackground='white',font=(FONT,9))
        style.map('Nav.Treeview',background=[('selected','#e9eaec')],foreground=[('selected','#111111')])
        label(self.nav,'项目资源',True,11).pack(fill='x',padx=14,pady=(14,6))
        self.tree=ttk.Treeview(self.nav,show='tree',style='Nav.Treeview',selectmode='browse')
        self.tree.column('#0',width=150,minwidth=60)
        for s,fn in [('页面设置',lambda:self.settings(2)),('图形设置',lambda:self.settings(1)),('＋  添加图层',lambda:self.settings(0))]:
            button(self.nav,s,fn,s.startswith('＋')).pack(side='bottom',fill='x',padx=10,pady=3)
        h=ttk.Scrollbar(self.nav,orient='horizontal',command=self.tree.xview)
        h.pack(side='bottom',fill='x');self.tree.configure(xscrollcommand=h.set)
        self.tree.pack(fill='both',expand=True,padx=5)
        self.tree.bind('<ButtonRelease-1>',self.safe(self.tree_pick))
        self.tree.bind('<Button-3>',self.safe(self.tree_context))
        self.tree.bind('<Return>',self.safe(self.tree_pick))
        self.tree.bind('<Double-Button-1>',self.safe(lambda e:self.edit_style() if self.tree.identify_row(e.y).startswith('l') else None))
    def tree_context(self,e):
        node=self.tree.identify_row(e.y)
        if node.startswith('p:'):return self.panel_context(e,int(node[2:]))
    def add_delete_item(self,menu,index):
        panels=self.project['panels']
        target=panels[index]
        name=target.get('title') or ('子图 '+str(index+1))
        def run():
            if index<len(self.project['panels']) and self.project['panels'][index] is target:
                self.remove_panel(index)
        menu.add_command(label='复制子图',command=self.safe(lambda:self.quick_panel(index)),state='normal' if len(panels)<26 else 'disabled')
        menu.add_command(label='替换数据…',command=self.safe(lambda:self.replace_data(index)),state='normal' if target['layers'] else 'disabled')
        menu.add_command(label='风格与配色…',command=self.safe(lambda:self.edit_appearance(index)))
        menu.add_separator()
        menu.add_command(label='删除子图',accelerator=chr(97+index)+'  '+name[:14],
                         state='normal' if len(panels)>1 else 'disabled',command=self.safe(run))
        self.panel_popup=menu
    def panel_context(self,e,index):
        old=getattr(self,'panel_popup',None)
        if old and old.winfo_exists():old.destroy()
        menu=tk.Menu(self,tearoff=False)
        self.add_delete_item(menu,index)
        try:menu.tk_popup(e.x_root,e.y_root)
        finally:menu.grab_release()
        return 'break'
    def remove_panel(self,index=None):
        # 使用右键命中的子图，避免误删当前选中的其他子图。
        i=self.panel_index if index is None else index
        draft=copy.deepcopy(self.project);items=draft['panels']
        if len(items)<=1:
            self.status_var.set('至少保留一幅子图。');return
        custom=any(p['rowspan']!=1 or p['colspan']!=1 for p in items)
        removed=items.pop(i)
        if not custom:
            cols=math.ceil(math.sqrt(len(items)))
            draft.update(rows=math.ceil(len(items)/cols),cols=cols)
            for j,panel in enumerate(items):panel['row'],panel['col']=divmod(j,cols)
        else:
            draft['rows']=max(p['row']+p['rowspan'] for p in items)
            draft['cols']=max(p['col']+p['colspan'] for p in items)
        if i==0:
            items[0].update(sharex=False,sharey=False)
        render_project(draft,self.datasets)
        self.panel_index=min(self.panel_index-int(i<self.panel_index),len(items)-1)
        self.project=draft;self.track=None;self.drag=None
        self.sync_global();self.sync_panels();self.refresh()
        self.status_var.set('已删除子图 '+chr(97+i)+'  '+removed['title']+'   ·   Ctrl+Z 撤销')
    def tree_pick(self,e):
        node=self.tree.focus()
        if node.startswith('d:'):
            self.dataset_combo.current(int(node[2:]));self.dataset_changed();self.settings(0)
        elif node.startswith('p:'):self.select(int(node[2:]))
        elif node.startswith('l:'):
            _,i,j=node.split(':');self.select(int(i),int(j))
    def select(self,i,j=None):
        self.panel_index=i;self.sync_panels()
        if j is not None:self.sync_layers(j)
        self.track=None;self.clear_point()
        if self.focused:self.display()
        else:self.sync_ui();self.outline()
    def current_layer(self):
        layers=self.panel['layers']
        if self.layer_index is not None and 0<=self.layer_index<len(layers):return layers[self.layer_index]
    def make_controls(self,host,vertical):
        f=band(host);f.pack(fill='x',padx=13 if vertical else 2)
        self.quick[vertical]=controls={}
        if vertical:
            label(f,'图层属性',True,11).pack(fill='x',pady=(14,4))
            self.info=label(f,'');self.info.pack(fill='x')
            rule(f)
            label(f,'数据映射',True).pack(fill='x',pady=3)
            self.mapping=label(f,'',justify='left');self.mapping.pack(fill='x',pady=4)
            rule(f);label(f,'曲线样式',True).pack(fill='x',pady=3)
        def line(title):
            r=band(f)
            if vertical:r.pack(fill='x',pady=2)
            else:r.pack(side='left',padx=4)
            label(r,title,size=9 if vertical else 8).pack(side='left',padx=(0,5))
            return r
        r=line('颜色')
        swatch=button(r,'  ',self.choose_color);swatch.config(padx=4,pady=0,font=(FONT,7),text='…',fg='white')
        swatch.pack(side='right',padx=3);controls['color']=swatch
        for color in ['#191919','#7e5795','#3a61a3','#cf673f','#177c78']:
            b=button(r,'',lambda c=color:self.quick_change(color=c))
            b.config(bg=color,padx=0,pady=0,width=2,font=(FONT,7));b.pack(side='right',padx=2)
        for key,name,values in [('linewidth','线宽',[.5,1,1.5,2,2.5,3,4,5]),('smooth','平滑窗口' if vertical else '平滑',[1,3,5,11,21,41,101])]:
            if vertical and key=='smooth':rule(f);label(f,'曲线处理',True).pack(fill='x',pady=2)
            combo=ttk.Combobox(line(name),width=9 if vertical else 5,values=values,state='readonly')
            combo.pack(side='right');controls[key]=combo
            combo.bind('<<ComboboxSelected>>',self.safe(lambda e,k=key:self.quick_change(**{k:float(e.widget.get()) if k=='linewidth' else int(e.widget.get())})))
        for key,name in [('raw','叠加原始线' if vertical else '原始线'),('peaks','标注最高峰' if vertical else '峰值'),('guide','均值参考线' if vertical else '均值')]:
            v=tk.BooleanVar();check=ttk.Checkbutton(line(name),variable=v,command=self.safe(lambda k=key,t=v:self.quick_change(**{k:int(t.get())})))
            check.pack(side='right');controls[key]=(check,v)
        if vertical:
            rule(f)
            for title,cmd in [('图层样式与拟合',self.edit_style),('抽稀与右 Y 轴',self.options),('坐标轴与布局',lambda:self.settings(1))]:
                ttk.Button(f,text=title,command=self.safe(cmd)).pack(fill='x',pady=2)
    def edit_style(self):
        if not self.current_layer():raise ValueError('请先选择一个图层。')
        self.show_popup(self.style_window)
    def pick_color(self):
        color=colorchooser.askcolor(color=to_hex(self.color_var.get()),parent=self.style_window)[1]
        if color:self.color_var.set(color)
    def choose_color(self):
        l=self.current_layer()
        if l:
            c=colorchooser.askcolor(color=to_hex(l['color']),parent=self)[1]
            if c:self.quick_change(color=c)
    def peak(self):self.quick_change(peaks=0 if (self.current_layer() or {}).get('peaks') else 1)
    def quick_change(self,**kw):
        l=self.current_layer()
        if not l:raise ValueError('请先添加图层。')
        if not set(kw)<=set(['linewidth','color']) and l['kind'] not in ('line','scatter'):raise ValueError('请选择折线或散点。')
        i=self.layer_index
        layers=copy.deepcopy(self.panel['layers']);layers[i].update(kw)
        try:self.change(layers=layers);self.sync_layers(i)
        finally:self.sync_ui()
    def sync_ui(self):
        if not self.ready or self.panel_index>=len(self.project['panels']):return
        l=self.current_layer() or {}
        datasets=list(self.datasets.values())
        tree=self.tree;tree.delete(*tree.get_children())
        tree.insert('','end',iid='datasets',text=f'数据集   {len(datasets)}',open=True)
        for i,d in enumerate(datasets):tree.insert('datasets','end',iid=f'd:{i}',text=d.name)
        tree.insert('','end',iid='panels',text='图形与图层',open=True)
        for i,p in enumerate(self.project['panels']):
            tree.insert('panels','end',iid=f'p:{i}',text=chr(i+97)+'   '+(p['title'] or '未命名子图'),open=i==self.panel_index)
            for j,it in enumerate(p['layers']):
                tree.insert(f'p:{i}','end',iid=f'l:{i}:{j}',text=it['label'] or it['kind'])
        node=f'l:{self.panel_index}:{self.layer_index}' if l else f'p:{self.panel_index}'
        tree.column('#0',width=max(165,min(520,max([len(d.name) for d in datasets]+[len(p['title']) for p in self.project['panels']]+[0])*10+65)))
        tree.selection_set(node);tree.focus(node);tree.see(node)
        for w in self.panelbar.winfo_children():w.destroy()
        count=len(self.project['panels'])
        self.plus=button(self.panelbar,'＋',self.quick_panel)
        self.plus.configure(font=(FONT,11,'bold'),bg='#edeff1',pady=1,padx=10)
        self.plus.bind('<Enter>',lambda e:self.status_var.set('新建空白子图并自动排版  ·  Ctrl+Z 撤销'))
        self.plus.pack(side='right',padx=4)
        if count<=5:
            for i,p in enumerate(self.project['panels']):
                title=p['title'] or '子图 '+str(i+1)
                tab=button(self.panelbar,chr(i+97)+'  '+title[:(5 if count>=4 else 8)]+('…' if len(title)>(5 if count>=4 else 8) else ''),lambda j=i:self.select(j),i==self.panel_index)
                tab.pack(side='left',padx=1)
                tab.bind('<Button-3>',self.safe(lambda e,j=i:self.panel_context(e,j)))
        else:
            cb=ttk.Combobox(self.panelbar,state='readonly',values=[chr(i+97)+'  '+p['title'] for i,p in enumerate(self.project['panels'])],width=32)
            cb.bind('<Button-3>',self.safe(lambda e:self.panel_context(e,self.panel_index)))
            cb.current(self.panel_index);cb.pack(side='left');cb.bind('<<ComboboxSelected>>',self.safe(lambda e:self.select(cb.current())))
        self.info.config(text=f"图 {chr(97+self.panel_index)}   /   "+(l.get('label') or '未选择图层'))
        self.mapping.config(text=f"X     {l.get('x','—')}\nY     {l.get('y','—')}")
        for controls in self.quick.values():
            controls['color'].configure(bg=to_hex(l.get('color','#aaaaaa')))
            for key in ('linewidth','smooth'):
                controls[key].set(l.get(key,1));controls[key].configure(state='readonly' if l and (key=='linewidth' or l['kind'] in ('line','scatter')) else 'disabled')
            for key in ('peaks','raw','guide'):
                check,v=controls[key];v.set(bool(l.get(key)));check.configure(state='normal' if l.get('kind') in ('line','scatter') else 'disabled')
        if self.view==2:self.load_table()
        if len(self.project['panels'])==1 and not self.project['panels'][0]['layers']:
            self.blank.place(relx=.5,rely=.47,anchor='center')
            self.hint.config(text='选择 X 和 Y 列，点击添加图层' if datasets else '拖入文件，或打开已有项目')
            self.start.winfo_children()[0].config(text='选择数据列' if datasets else '导入数据',command=self.safe((lambda:self.settings(0)) if datasets else self.import_dialog))
        else:self.blank.place_forget()

    def table_layout(self):
        f=self.tablepane
        self.tabtitle=label(f,'数据表',True,9);self.tabtitle.pack(fill='x',padx=12,pady=9)
        nav=band(f);nav.pack(side='bottom',fill='x')
        button(nav,'上一页',lambda:self.flip(-1)).pack(side='left')
        button(nav,'下一页',lambda:self.flip(1)).pack(side='right')
        self.pageno=label(nav,'');self.pageno.pack(expand=True)
        jump=band(f);jump.pack(side='bottom',fill='x')
        self.jump=ttk.Entry(jump,width=8);self.jump.pack(side='left',padx=6)
        self.jump.bind('<Return>',self.safe(lambda e:self.locate(int(self.jump.get())-1)))
        button(jump,'定位行',lambda:self.locate(int(self.jump.get())-1)).pack(side='left')
        button(jump,'公式列',self.formula).pack(side='right')
        ttk.Style(self).configure('Sheet.Treeview',rowheight=28,font=('Consolas',9))
        self.table=ttk.Treeview(f,style='Sheet.Treeview',show='headings',selectmode='browse')
        for k,s,d in [('x','bottom','horizontal'),('y','right','vertical')]:
            bar=ttk.Scrollbar(f,orient=d,command=getattr(self.table,k+'view'));bar.pack(side=s,fill=k)
            self.table.configure(**{k+'scrollcommand':bar.set})
        self.table.pack(fill='both',expand=True)
        self.table.bind('<ButtonRelease-1>',self.safe(lambda e:self.from_row(self.table.identify_row(e.y))))
        self.table.bind('<KeyRelease>',self.safe(lambda e:self.from_row(self.table.focus())))
    def active_ds(self):
        l=self.current_layer()
        if l:return self.datasets.get(l['dataset'])
        try:return self.selected_dataset()
        except ValueError:return None
    def load_table(self):
        d=self.active_ds()
        if d is None:
            self.table.delete(*self.table.get_children());self.table['displaycolumns']='#all';self.table['columns']=()
            self.tabtitle.config(text='请先导入数据');self.table_key=None;self.pageno.config(text='');return
        if not self.table_key or self.table_key[0]!=id(d):self.page=0
        layer=self.current_layer() or {}
        priority=list(dict.fromkeys(k for k in [layer.get('x'),layer.get('y')] if k in d.frame))
        key=(id(d),self.page,tuple(priority))
        if self.table_key==key:return
        if self.track and self.track[0]!=d.id:self.track=None
        self.table_key=key;f=d.frame;start=self.page*300
        self.table.delete(*self.table.get_children())
        self.table['displaycolumns']='#all'
        self.table['columns']=list(range(len(f.columns)+1))
        self.tabtitle.config(text=f'{len(f):,} 行   ·   {d.name[:19]}')
        for j,name in enumerate(['行',*f.columns]):
            self.table.heading(j,text=name);self.table.column(j,width=52 if not j else max(101,min(210,len(str(name))*10+24)),stretch=False,anchor='e')
        order=[0]+[1+list(f.columns).index(k) for k in priority]
        self.table['displaycolumns']=order+[i for i in range(len(f.columns)+1) if i not in order]
        self.table.xview_moveto(0)
        for r,row in enumerate(f.iloc[start:start+300].itertuples(index=False,name=None),start):
            self.table.insert('','end',iid=str(r),values=[r+1,*['—' if pd.isna(v) else f'{v:.7g}' if isinstance(v,float) else str(v) for v in row]])
        self.pageno.config(text=f'{self.page+1} / {math.ceil(len(f)/300)}')
    def flip(self,n):
        d=self.active_ds()
        if d and 0<=(self.page+n)*300<len(d.frame):
            self.page+=n;self.load_table();self.table.yview_moveto(0)
    def from_row(self,node):
        if node:self.locate(int(node))
    def locate(self,r):
        d=self.active_ds();l=self.current_layer()
        if not d or not 0<=r<len(d.frame):raise ValueError('请填写有效的数据行号，从 1 开始。')
        self.page=r//300;self.load_table()
        self.table.selection_set(str(r));self.table.focus(str(r));self.table.see(str(r));self.table.yview_moveto(max(0,r%300-9)/max(1,len(self.table.get_children())))
        self.jump.delete(0,'end');self.jump.insert(0,str(r+1))
        self.track=(d.id,r);self.draw_point()
    def clear_point(self):
        for shape in self.shapes:
            try:shape.remove()
            except (ValueError,NotImplementedError):pass
        self.shapes=[]
    def draw_point(self):
        self.clear_point();self.canvas.draw_idle()
        l=self.current_layer()
        if not self.track or not l or self.view!=2 or self.track[0]!=l['dataset']:return
        d=self.active_ds();r=self.track[1]
        if l['kind'] not in ('line','scatter') or r>=len(d.frame):
            self.status_var.set('数据行 '+str(r+1)+' · 图表联动支持折线和散点');return
        x=float(d.frame[l['x']].iloc[r]);y=float(d.frame[l['y']].iloc[r])
        self.status_var.set(f'数据行 {r+1:,}   ·   原始 X  {x:.8g}    Y  {y:.8g}   ·   游标仅用于预览')
        if not np.isfinite(x+y):return
        for a in self.figure.axes:
            if getattr(a,'_panel',None)!=self.panel_index:continue
            if not any(getattr(s,'_layer_no',None)==self.layer_index for s in [*a.lines,*a.collections]):continue
            if not min(a.get_ylim())<=y<=max(a.get_ylim()):continue
            # 十字定位使用原始行，不把被抽稀掉的行当成平滑结果。
            from matplotlib.lines import Line2D
            for obj in (Line2D([x,x],[0,1],transform=a.get_xaxis_transform(),color='#6b7078',ls='--',lw=.9,zorder=12),
                        Line2D([x],[y],transform=a.transData,marker='o',ms=8,mec='white',mew=1.4,color=BLACK,zorder=13)):
                a.add_artist(obj);self.shapes.append(obj)
            note=a.annotate(f'  #{r+1}   {y:.6g}  ',(x,y),xytext=(7,-17) if x<np.mean(a.get_xlim()) else (-7,-17),ha='left' if x<np.mean(a.get_xlim()) else 'right',textcoords='offset points',color='white',fontsize=8,bbox=dict(fc=BLACK,ec='none',pad=3),zorder=14)
            note.set_in_layout(False);self.shapes.append(note)
    def pick(self,e):
        if self.toolbar.mode or e.mouseevent.button!=1 or not hasattr(e.artist,'_source') or not len(e.ind):return
        a=e.artist.axes
        if a.legend_ and a.legend_.contains(e.mouseevent)[0]:return
        i=getattr(a,'_panel',self.panel_index);j=getattr(e.artist,'_layer_no',None)
        if i!=self.panel_index or j!=self.layer_index:
            self.panel_index=i;self.sync_panels()
            if j is not None:self.sync_layers(j)
            self.sync_ui();self.outline()
        if e.mouseevent.dblclick:return
        if self.view!=2:return super().pick(e)
        artist=e.artist;key,rows=artist._source
        pts=artist.get_offsets() if hasattr(artist,'get_offsets') else artist.get_xydata()
        delta=a.transData.transform(pts[e.ind])-[e.mouseevent.x,e.mouseevent.y]
        self.locate(int(rows[e.ind[np.argmin(np.sum(delta**2,axis=1))]]))
    def double(self,e):
        if not e.dblclick or self.toolbar.mode or not e.inaxes or e.button!=1:return
        if any(hasattr(s,'_source') and s.contains(e)[0] for s in [*e.inaxes.lines,*e.inaxes.collections]):self.edit_style()
        elif not self.drag:self.toggle_focus()
    def press(self,e):
        before=self.panel_index
        super().press(e)
        if e.button==1 and not self.toolbar.mode and e.inaxes and getattr(e.inaxes,'_panel',None)==self.panel_index and not self.panel['layers'] and len(self.project['panels'])>1:
            self.settings(0)
        if before!=self.panel_index:self.sync_ui();self.outline()
    def outline(self):
        for a in self.figure.axes:
            if getattr(a,'_panel',None) is None:continue
            active=not self.focused and len(self.project['panels'])>1 and a._panel==self.panel_index
            if not hasattr(a,'_border10'):
                a._border10=Rectangle((0,0),1,1,transform=a.transAxes,fill=False,clip_on=False,color=BLACK,lw=1.6,zorder=30)
                a._border10.set_in_layout(False);a.add_artist(a._border10)
            a._border10.set_visible(active)
        self.canvas.draw_idle()
    def display(self):
        # 单图仅改变预览，项目本身继续保存多图布局。
        if not self.ready:return
        self.shapes=[]
        if self.focused and (len(self.project['panels'])>1 or self.project['rows']!=1 or self.project['cols']!=1):
            p=copy.deepcopy(self.panel);p.update(row=0,col=0,rowspan=1,colspan=1,sharex=False,sharey=False)
            if p['letter']:p.update(letter=False,title='('+chr(97+self.panel_index)+')  '+p['title'])
            render_project(dict(self.project,rows=1,cols=1,panels=[p]),self.datasets,figure=self.figure)
            for a in self.figure.axes:
                if hasattr(a,'_panel'):a._panel=self.panel_index
        else:render_project(self.project,self.datasets,figure=self.figure)
        for ax in self.figure.axes:
            j=getattr(ax,'_panel',None)
            if j is not None and len(self.project['panels'])>1 and not self.project['panels'][j]['layers']:
                ax.text(.5,.5,'点击添加图层',transform=ax.transAxes,ha='center',va='center',color='#71757b',fontsize=10,fontfamily='Microsoft YaHei')
        self._fit_preview();self._queue_preview_fit();self.sync_ui();self.outline();self.draw_point()
    def refresh(self):
        if not self.ready:return super().refresh()
        if self.focused:render_project(self.project,self.datasets)
        self.display();self.record()
    def restore(self,state):
        self.track=None;super().restore(state);self.display()
    def sync_layers(self,index=None):
        super().sync_layers(index)
        if self.ready:self.sync_ui()
    def load_demo(self):
        super().load_demo()
        if self.ready and not self.paused:self.switch(0)
    def sync_datasets(self,selected=None):
        super().sync_datasets(selected)
        if self.ready and self.panel_index<len(self.project['panels']):self.sync_ui()
    def layer_changed(self):
        super().layer_changed()
        if self.ready:self.sync_ui()
    def panel_changed(self):
        before=self.panel_index
        super().panel_changed()
        self.style_picked=False;self.sync_look()
        if self.ready and self.focused and before!=self.panel_index:self.display()
        elif self.ready:self.outline()
    def add_layers(self):
        super().add_layers();self.back_to_tree()
    def preview_import(self,paths):
        before=len(self.datasets);super().preview_import(paths)
        if len(self.datasets)>before:
            self.sync_ui();self.settings(0)
            self.status_var.set('已导入数据  ·  选择 X、Y 后点「添加图层」绘制到当前子图  ·  点底部 ＋ 新建子图')
    def formula(self):
        super().formula();self.sync_ui()
    def _show_editor(self):
        super()._show_editor()
        if self.ready:self.defer_widths()


def inspect_ui(a,d):
    d.mkdir(parents=True,exist_ok=True)
    result=[]
    def fail(e):
        raise e
    a.report_error=fail
    def snap(name):
        from PIL import ImageGrab
        a.update_idletasks();a.update();a.canvas.draw();a.update()
        x,y=a.winfo_rootx(),a.winfo_rooty()
        a.after(150);a.update()
        ImageGrab.grab((x,y,x+a.winfo_width(),y+a.winfo_height()),all_screens=True).save(d/(name+'.png'))
    try:
        a.attributes('-topmost',True);a.geometry('1400x840+10+10');a.lift();a.update()
        import webbrowser
        called=[]
        original=webbrowser.open
        try:
            webbrowser.open=lambda url:called.append(url) or True
            a.focus_force();a.update();a.event_generate('<F12>');a.update()
            assert called and called[0].endswith('guide.html')
            assert (RESOURCE/'guide.html').read_text('utf8').count('<article>')==27
            result.append('guide_F12')
        finally:webbrowser.open=original
        snap('start');a.load_demo();a.update()
        assert len(a.figure.axes)==4
        a.select(1);a.quick_change(color='#177c78',linewidth=2,smooth=11,raw=1,guide=1,peaks=1)
        a.travel(False);a.travel(True)
        result.append('A')
        snap('A')
        a.focus_force();a.update();a.event_generate('<F2>');a.update();assert a.view==1
        assert len(a.figure.axes)==1 and a.figure.axes[0]._panel==1
        assert len(a.project['panels'])==4
        snap('B');result.append('B')
        a.event_generate('<F3>');a.update();assert a.view==2;a.locate(350);a.update()
        assert a.table.selection()==('350',) and len(a.shapes)>0
        a.canvas.draw()
        line=next(l for l in a.figure.axes[0].lines if hasattr(l,'_source'))
        pt=line.axes.transData.transform(line.get_xydata()[108])
        a.pick(SimpleNamespace(artist=line,ind=[108],mouseevent=MouseEvent('button_press_event',a.canvas,*pt,button=1)))
        assert a.table.selection()==('108',)
        snap('C');result.append('C')
        a.export_to(d/'bundle');a.save_to(d/'project.json')
        assert len(load_project(d/'project.json')[0]['panels'])==4
        a.event_generate('<F1>');a.update();assert a.view==0;a.settings(0);a.update();snap('settings')
        a.back_to_tree();a.update();assert len(a.figure.axes)==4
        a.geometry('1180x740+10+10');a.update();snap('small')
        a.toggle_props();a.toggle_side();a.toggle_focus();a.toggle_focus()
        result.append('switch_export')
    except Exception:result.append(traceback.format_exc())
    finally:
        (d/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8');a.destroy()

def check101(a,folder):
    folder.mkdir(parents=True,exist_ok=True)
    report=[]
    def fail(e):raise e
    a.report_error=fail
    def visible(tag):
        a.update();a.after(80);a.update()
        report.append([tag,a.paper.winfo_ismapped(),a.paper.winfo_width(),a.panel_index,a.project['rows'],a.project['cols']])
        assert a.paper.winfo_ismapped() and a.paper.winfo_width()>400
        assert a.plus.winfo_ismapped()
    def confirm():
        w=next(w for w in a.winfo_children() if isinstance(w,Preview))
        b=next(c for c in w.winfo_children()[0].winfo_children() if isinstance(c,ttk.Button) and c.cget('text')=='导入勾选项')
        b.invoke()
    try:
        a.geometry('1180x740+25+25');a.sizes=[240,1438,374,373]
        a.switch(0);visible('A')
        file=folder/'中文 数据.csv';file.write_text('Time,Value\n0,1\n1,4\n2,2\n','utf8')
        for j in range(2):
            if j:a.plus.invoke();visible('plus')
            a.after(250,confirm);a.preview_import([file]);visible('import')
            a.add_layers();visible('draw')
            assert len(a.figure.axes[j].lines)==1
        a.save_to(folder/'two.json')
        a.switch(1);visible('B');a.plus.invoke();visible('plus from B')
        assert a.view==0 and a.panel_index==2
        a.travel(False);visible('undo');assert len(a.project['panels'])==2
        a.travel(True);visible('redo')
        a.plus.invoke();visible('four')
        assert len(a.project['panels'])==4 and len(a.figure.axes)==4
        assert len(a.figure.axes[0].lines)==1
        a.switch(2);visible('C');a.switch(0);visible('A again')
        a.saved=a.last;a.open_from(folder/'two.json');visible('reopened')
        assert len(a.figure.axes)==2 and all(len(ax.lines)==1 for ax in a.figure.axes)
        a.panel['rowspan']=2;a.project['rows']=2;a.refresh();a.plus.invoke();visible('spans')
        assert a.project['panels'][0]['rowspan']==2 and (a.panel['row'],a.panel['col'])==(1,1)
        report.append('PASS')
    except Exception:report.append(traceback.format_exc())
    finally:
        (folder/'check.json').write_text(json.dumps(report,ensure_ascii=False),'utf8')
        a.destroy()


def check102(a,path):
    path.mkdir(parents=True,exist_ok=True)
    # 验收模式截获模态弹出调用，仍由 Tk 的右键事件建菜单并执行真实命令。
    tk.Menu.tk_popup=lambda menu,*args:None
    res=[]
    def choose(disabled=False):
        m=a.panel_popup
        assert m.entrycget('end','label')=='删除子图'
        assert (m.entrycget('end','state')=='disabled')==disabled
        m.unpost();m.invoke('end');a.update()
    def tab(i):
        a.panelbar.winfo_children()[i+1].event_generate('<Button-3>',x=4,y=4)
    try:
        a.update();tab(0);choose(True)
        a.load_demo();a.update()
        original=copy.deepcopy(a.project);old=original['panels'];keys=list(a.datasets)
        tab(2);choose()
        assert [p['title'] for p in a.project['panels']]==[old[i]['title'] for i in (0,1,3)]
        assert list(a.datasets)==keys and a.panel_index==0
        res.append('unselected')
        a.travel(False);assert a.project==original
        a.travel(True);assert len(a.project['panels'])==3
        res.append('undo redo')
        a.canvas.draw();ax=a.figure.axes[1]
        xy=ax.transAxes.transform((.5,.5))
        a.press(MouseEvent('button_press_event',a.canvas,*xy,button=3));choose()
        assert len(a.project['panels'])==2 and a.project['rows']==1
        res.append('canvas')
        a.tree.see('p:0');a.update();x,y,w,h=a.tree.bbox('p:0')
        a.tree.event_generate('<Button-3>',x=x+20,y=y+h//2);choose()
        assert len(a.project['panels'])==1
        tab(0);choose(True);res.append('tree last')
        a.saved=a.last;a.load_demo();a.quick_panel();a.quick_panel();a.update()
        tab(0);choose();assert len(a.project['panels'])==5
        a.save_to(path/'five.json');assert len(load_project(path/'five.json')[0]['panels'])==5
        res.append('dropdown save PASS')
    except Exception:res.append(traceback.format_exc())
    finally:
        (path/'result.json').write_text(json.dumps(res,ensure_ascii=False),'utf8')
        a.destroy()


def check103(a,root):
    root.mkdir(parents=True,exist_ok=True)
    notes=[]
    def fail(exc):raise exc
    a.report_error=fail
    tk.Menu.tk_popup=lambda *args:None
    def run_menu(index,name):
        a.update()
        a.panelbar.winfo_children()[index+1].event_generate('<Button-3>',x=4,y=5)
        m=a.panel_popup;m.invoke(name);a.update()
    def children(parent):
        for w in parent.winfo_children():
            yield w
            yield from children(w)
    try:
        data1=root/'原始.csv';data2=root/'替换.csv'
        data1.write_text('time,temp,error\n0,2,1\n1,3,1\n2,5,1\n','utf8')
        data2.write_text('time,signal,error\n0,3,1\n1,7,1\n2,8,1\n','utf8')
        d,e=a.import_paths([data1,data2])
        l=new_layer(d.id,'time','temp');l.update(color='#abcdef',linewidth=2.5,peaks=1,fit='linear')
        a.panel.update(title='Source',layers=[l],marks=[dict(kind='x',v=[1])])
        a.sync_panels();a.refresh()
        before=copy.deepcopy(a.panel)
        run_menu(0,'复制子图')
        assert a.panel_index==1 and dict(a.panel,col=0)==before
        assert a.panel['layers'][0] is not a.project['panels'][0]['layers'][0]
        notes.append('copy')
        run_menu(1,'替换数据…')
        dialog=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and w.title().startswith('替换子图数据'))
        combos=[c for c in children(dialog) if isinstance(c,ttk.Combobox)]
        combos[0].current(1);combos[0].event_generate('<<ComboboxSelected>>');a.update()
        assert combos[2].get()=='time' and combos[3].get()==''
        apply=next(w for w in children(dialog) if isinstance(w,tk.Button) and w.cget('text')=='应用替换')
        apply.invoke();assert a.panel['layers'][0]['dataset']==d.id
        combos[3].set('signal');apply.invoke();a.update()
        assert not dialog.winfo_exists() and a.panel['layers'][0]==dict(l,dataset=e.id,y='signal')
        assert a.project['panels'][0]==before
        notes.append('replace renamed columns + missing rollback')
        messagebox.askyesnocancel=lambda *args,**kw:False
        a.style_var.set('IEEE');a.fontsize_var.set('13');a.apply_global()
        assert a.panel['appearance']['style']=='ieee' and a.project['panels'][0]==before
        assert a.figure.axes[0].get_lines()[0].get_color()=='#abcdef'
        assert to_hex(a.figure.axes[1].get_lines()[0].get_color())=='#000000'
        a.select(0);assert a.style_var.get()=='Science'
        a.select(1);assert a.style_var.get()=='IEEE'
        notes.append('independent style + font')
        entry={'colors':['#117755','#552244'],'id':'test-1','group':'test'}
        a.choose_palette(entry);assert a.project['panels'][0]==before
        assert a.panel['layers'][0]['color']=='#117755'
        saved=copy.deepcopy(a.project)
        messagebox.askyesnocancel=lambda *args,**kw:None
        a.style_var.set('Nature');a.apply_global();a.choose_palette(None);assert a.project==saved
        a.save_to(root/'pair.json');a.saved=a.last;a.open_from(root/'pair.json')
        assert a.project==saved
        a.export_to(root/'bundle');notes.append('local palette + cancel + save reopen export')
        messagebox.askyesnocancel=lambda *args,**kw:True
        a.style_var.set('Bright');a.apply_global()
        assert all({**a.project,**p.get('appearance',{})}['style']=='bright' for p in a.project['panels'])
        a.choose_palette(entry)
        assert all(p['layers'][0]['color']=='#117755' for p in a.project['panels'])
        a.travel(False);a.travel(False);assert a.project==saved
        notes.append('all + undo PASS')
    except Exception:notes.append(traceback.format_exc())
    finally:
        (root/'checks.json').write_text(json.dumps(notes,ensure_ascii=False),'utf8');a.destroy()


if __name__=='__main__':
    ui=Desktop()
    if '--check103' in sys.argv:ui.after(400,lambda:check103(ui,Path(sys.argv[-1])))
    elif '--check102' in sys.argv:ui.after(450,lambda:check102(ui,Path(sys.argv[-1])))
    elif '--check101' in sys.argv:ui.after(450,lambda:check101(ui,Path(sys.argv[-1])))
    elif '--inspect' in sys.argv:ui.after(550,lambda:inspect_ui(ui,Path(sys.argv[-1])))
    elif '--verify' in sys.argv:ui.after(350,lambda:verify(ui,Path(sys.argv[-1])))
    elif '--demo' in sys.argv:ui.after(200,ui.safe(ui.load_demo))
    elif '--smoke' in sys.argv:
        ui.ask_scope=lambda what:True;ui.preview_import=ui.import_paths;ui.confirm=lambda:True
        ui.after(350,lambda:ui.smoke(Path(sys.argv[-1])))
    ui.mainloop()
