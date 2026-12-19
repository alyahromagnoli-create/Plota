import ast,operator,re
from tkinter import simpledialog
import numpy as np
import pandas as pd
import dataio
from app import *
import app as legacy

FITS.update({'指数':'exp','幂函数':'power','高斯':'gauss','Logistic':'logistic'})
def stamp():
    return datetime.now().strftime('%Y%m%d_%H%M%S_%f')

def calculate(frame,expr):
    # 只解释有限的数值运算及列引用，不执行用户代码。
    funcs={'sqrt':np.sqrt,'log':np.log,'log10':np.log10,'exp':np.exp,'abs':np.abs,'sin':np.sin,'cos':np.cos}
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Pow:operator.pow}
    def walk(n):
        if isinstance(n,ast.Constant) and type(n.value) in (float,int):return float(n.value)
        if isinstance(n,ast.Name) and n.id in frame:return frame[n.id].to_numpy(float)
        if isinstance(n,ast.List) and len(n.elts)==1 and isinstance(n.elts[0],ast.Constant):return frame[str(n.elts[0].value)].to_numpy(float)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -walk(n.operand)
        if isinstance(n,ast.BinOp) and type(n.op) in ops:return ops[type(n.op)](walk(n.left),walk(n.right))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in funcs and len(n.args)==1 and not n.keywords:return funcs[n.func.id](walk(n.args[0]))
        raise ValueError('请检查列名和运算符。')
    with np.errstate(divide='raise',invalid='raise',over='raise'):
        return walk(ast.parse(re.sub(r'\[([^\]]+)\]',lambda m:'['+repr(m[1])+']',expr.replace('^','**')),mode='eval').body)

def convert(ds,types):
    f=ds.frame.copy()
    result={};missing={}
    for c in f:
        s=f[c];t=s.astype(str).where(s.notna(),'')
        typ=types.get(c,'自动')
        blank=s.isna()|t.str.strip().eq('')
        m=blank|t.str.strip().str.lower().isin(['nan','na','n/a','none','null'])
        v=pd.to_numeric(s.where(~m),errors='coerce')
        bad=~m&v.isna()
        if typ=='数值' and bad.any():raise ValueError(f'{c} 有 {bad.sum()} 个非数值，请改为文本或清理源数据。')
        if typ=='文本' or (typ=='自动' and (bad.any() or t.str.match(r'^0\d+$').any() or not v.notna().any())):
            result[c]=t.where(~blank,'');missing[c]=int(blank.sum())
        else:result[c]=v;missing[c]=int(m.sum())
    return pd.DataFrame(result),missing

class Preview(tk.Toplevel):
    def __init__(self,owner,path):
        super().__init__(owner)
        self.title('导入预览   /   '+path.name);self.transient(owner);self.minsize(740,390)
        self.geometry(f'{min(1000,owner.winfo_screenwidth()-60)}x{min(660,owner.winfo_screenheight()-90)}')
        self.result=[];self.path=path;self.owner=owner
        self.opt=dict(skiprows=int(owner.skip_var.get()),encoding=owner.encoding_var.get(),delimiter=owner.delim_var.get())
        self.items=[];self.index=None
        if path.suffix.lower() in ('.xls','.xlsx','.xlsm','.ods'):
            with pd.ExcelFile(path) as book:names=book.sheet_names
        else:names=[None]
        top=ttk.Frame(self,padding=10);top.pack(fill='x')
        ttk.Label(top,text='表头行（从 1 开始）').pack(side='left')
        self.h=ttk.Combobox(top,width=8,values=['自动','无表头','1','2','3','4','5']);self.h.pack(side='left')
        self.h.bind('<<ComboboxSelected>>',lambda e:self.read())
        ttk.Button(top,text='重读',command=self.read).pack(side='left')
        ttk.Label(top,text='   列').pack(side='left')
        self.col=ttk.Combobox(top,width=16,state='readonly');self.col.pack(side='left')
        self.col.bind('<<ComboboxSelected>>',lambda e:self.typeof())
        self.typ=ttk.Combobox(top,width=7,values=['自动','数值','文本'],state='readonly');self.typ.pack(side='left')
        self.typ.bind('<<ComboboxSelected>>',lambda e:self.change())
        ttk.Button(top,text='导入勾选项',style='Accent.TButton',command=owner.safe(self.accept)).pack(side='right')
        self.note=tk.StringVar();ttk.Label(self,textvariable=self.note,padding=10,wraplength=850).pack(side='bottom',fill='x')
        left=ttk.Frame(self);left.pack(side='left',fill='y')
        self.sheets=ttk.Treeview(left,show='tree',selectmode='browse');self.sheets.column('#0',width=185)
        sb=ttk.Scrollbar(left,command=self.sheets.yview);sb.pack(side='right',fill='y');self.sheets.configure(yscrollcommand=sb.set);self.sheets.pack(fill='both',expand=True)
        for j,name in enumerate(names):
            val=owner.header_var.get()
            h={'auto':'自动','none':'无表头'}.get(val) or str(int(val)+1)
            self.items.append(dict(sheet=name,h=h,types={},on=True))
            self.sheets.insert('','end',iid=str(j),text='☑ '+(name or path.name))
        self.sheets.bind('<<TreeviewSelect>>',lambda e:self.select())
        self.sheets.bind('<Button-1>',self.toggle)
        box=ttk.Frame(self);box.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(box,show='headings')
        for side,orient,axis in [('bottom','horizontal','x'),('right','vertical','y')]:
            bar=ttk.Scrollbar(box,orient=orient,command=getattr(self.tree,axis+'view'));bar.pack(side=side,fill=axis)
            self.tree.configure(**{axis+'scrollcommand':bar.set})
        self.tree.pack(fill='both',expand=True)
        self.sheets.selection_set('0');self.grab_set();self.sheets.bind('<space>',self.toggle_key)
    def toggle_key(self,e):
        key=self.sheets.selection()[0];it=self.items[int(key)];it['on']=not it['on']
        self.sheets.item(key,text=('☑ ' if it['on'] else '☐ ')+(it['sheet'] or self.path.name))
    def toggle(self,e):
        key=self.sheets.identify_row(e.y)
        if key and e.x<48:
            it=self.items[int(key)];it['on']=not it['on']
            self.sheets.item(key,text=('☑ ' if it['on'] else '☐ ')+(it['sheet'] or self.path.name))
    def select(self):
        if not self.sheets.selection():return
        self.index=int(self.sheets.selection()[0]);self.it=self.items[self.index]
        self.h.set(self.it['h']);self.read()
    def load(self,it):
        h=it['h'];header='auto' if h=='自动' else 'none' if h=='无表头' else int(h)-1
        if isinstance(header,int) and header<0:raise ValueError('表头行从 1 开始。')
        return load_file(self.path,sheet=it['sheet'],header=header,preview=True,**self.opt)
    def read(self):
        self.tree.delete(*self.tree.get_children());self.ds=None
        try:
            self.it['h']=self.h.get()
            self.ds=self.load(self.it)[0]
            self.col['values']=list(self.ds.frame.columns);self.col.current(0);self.typeof();self.paint()
        except Exception as e:self.note.set(str(e)+'   可取消勾选此页，或调整表头。')
    def typeof(self):self.typ.set(self.it['types'].get(self.col.get(),'自动'))
    def change(self):
        if self.ds is None:return
        self.it['types'][self.col.get()]=self.typ.get()
        try:self.paint()
        except Exception as e:self.note.set(str(e))
    def paint(self):
        f,missing=convert(self.ds,self.it['types'])
        self.tree.delete(*self.tree.get_children());self.tree['columns']=list(range(len(f.columns)))
        for j,c in enumerate(f):
            self.tree.heading(j,text=f"{c} · {'文本' if f[c].dtype==object else '数值'} · 缺 {missing[c]}")
            self.tree.column(j,width=166,stretch=False)
        for row in f.head(20).itertuples(index=False,name=None):self.tree.insert('','end',values=['—' if pd.isna(v) or v=='' else str(v) for v in row])
        self.note.set(f'共 {len(f):,} 行  ·  缺失 {sum(missing.values())} 格  ·  显示前 20 行。点击左侧方框可排除说明页。请核对首行，分类数据无标题时选「无表头」。')
    def accept(self):
        if self.h.get()!=self.it['h']:self.read();return
        out=[]
        for it in self.items:
            if not it['on']:continue
            for ds in self.load(it):
                ds.frame,miss=convert(ds,it['types'])
                if not len(ds.frame.select_dtypes('number').columns):raise ValueError(ds.name+' 没有数值列，请取消勾选该页。')
                ds.meta.setdefault('warnings',[]).extend(f'{c} 缺失 {n} 格' for c,n in miss.items() if n)
                out.append(ds)
        if not out:raise ValueError('请至少勾选一项。')
        self.result=out;self.destroy()


class Studio(App):
    def __init__(self):
        self.current=None;self.path=None;self.drag=None
        self.past=[];self.future=[];self.paused=True
        super().__init__()
        self.reset(None)
        self.recent_file=RUNTIME/'recent.json'
        try:self.recent=json.loads(self.recent_file.read_text('utf8'))
        except (OSError,ValueError):self.recent=[]
        bar=tk.Menu(self);self.config(menu=bar)
        def menu(label,items):
            m=tk.Menu(bar,tearoff=False)
            bar.add_cascade(label=label,menu=m)
            for title,fn in items:m.add_command(label=title,command=self.safe(fn))
            return m
        menu('项目',[('导入预览…',self.import_dialog),('打开项目…',self.open_dialog),('保存新版本    Ctrl+S',self.save_dialog),('另存为…',lambda:self.save_dialog(True)),('恢复自动备份…',self.recover)])
        self.mru=menu('最近打开',[]);self.populate()
        menu('编辑',[('撤销    Ctrl+Z',lambda:self.travel(False)),('重做    Ctrl+Y',lambda:self.travel(True)),('自定义公式列…',self.formula)])
        menu('曲线与坐标轴',[('平滑 / 抽稀 / 峰值 / 右 Y 轴…',self.options),('拟合模型…',lambda:self.show_popup(self.style_window)),('Y 轴断轴…',self.gap),('局部放大…',self.zoom),('清除断轴和放大图',lambda:self.change(gap=None,zoom=None)),('重置图例位置',lambda:self.change(legend_xy=None))])
        menu('标注',self.mark_commands())
        menu('模板与批量',[('保存当前图为模板…',self.template_save),('应用模板到所选数据…',self.template_apply),('批量绘图…',self.batch)])
        for key,fn in [('z',lambda:self.travel(False)),('y',lambda:self.travel(True)),('s',self.save_dialog)]:
            self.bind('<Control-'+key+'>',lambda e,f=fn:(self.safe(f)(),'break')[1])
        self.protocol('WM_DELETE_WINDOW',self.safe(self.close))
        for event,fn in [('button_press_event',self.press),('motion_notify_event',self.motion),('button_release_event',self.release),('pick_event',self.pick)]:
            self.canvas.mpl_connect(event,self.safe(fn))
        self.after(90000,self.auto)
    def snapshot(self):
        return copy.deepcopy(self.project),self.datasets.copy()
    def key(self):
        return json.dumps(self.project,sort_keys=True),tuple((k,id(v)) for k,v in self.datasets.items())
    def reset(self,path):
        self.paused=False;self.path=path;self.current=self.snapshot()
        self.last=self.saved=self.backed=self.key();self.past.clear();self.future.clear();self.caption()
    def caption(self):
        self.title('Plota 9   /   '+(self.path.stem if self.path else '未命名项目')+('  *' if self.last!=self.saved else ''))
    def record(self):
        if self.paused or self.last==self.key():return
        self.past=(self.past+[self.current])[-40:];self.future.clear()
        self.last=self.key();self.current=self.snapshot();self.caption()
    def refresh(self):
        super().refresh();self.record()
    def restore(self,state):
        p,d=state;self.project=copy.deepcopy(p);self.datasets=d.copy()
        self.panel_index=min(self.panel_index,len(p['panels'])-1)
        self.sync_global();self.sync_datasets()
        if not d:
            self.dataset_var.set('') if hasattr(self,'dataset_var') else self.dataset_combo.set('')
            self.y_list.delete(0,'end');self.info_var.set('暂无数据');self.x_var.set('')
        self.sync_panels();super().refresh()
        self.last=self.key();self.current=self.snapshot();self.caption()
    def travel(self,redo):
        src,dst=(self.future,self.past) if redo else (self.past,self.future)
        if src:
            dst.append(self.current);self.restore(src.pop());self._show_editor()
    def populate(self):
        self.mru.delete(0,'end')
        for path in self.recent:self.mru.add_command(label=path,command=self.safe(lambda p=path:self.open_from(Path(p))))
        if not self.recent:self.mru.add_command(label='暂无项目',state='disabled')
    def remember(self,path):
        self.recent=([str(path)]+[s for s in self.recent if s!=str(path)])[:10]
        self.populate()
        try:self.recent_file.write_text(json.dumps(self.recent),'utf8')
        except OSError as e:self.status_var.set('最近项目记录失败 '+str(e))
    def confirm(self):
        if self.saved==self.last:return True
        choice=messagebox.askyesnocancel('尚未保存','当前项目已更改，是否先保存？',parent=self)
        return choice is False or (choice is True and self.save_dialog())
    def close(self):
        if self.confirm():self.destroy()
    def save_dialog(self,as_new=False):
        if self.path and not as_new:
            name=re.sub(r'__v\d+$','',self.path.stem)
            path=self.path.with_name(name+'__v'+stamp().replace('_','')+'.json')
        else:
            s=filedialog.asksaveasfilename(parent=self,defaultextension='.json',filetypes=[('Plota 项目','*.json')],confirmoverwrite=False)
            if not s:return False
            path=Path(s)
            if path.exists():path=path.with_name(path.stem+'__v'+stamp().replace('_','')+'.json')
        self.save_to(path);self.path=path;self.saved=self.backed=self.last;self.caption();self.remember(path)
        self.status_var.set('已保存  '+str(path));return True
    def auto(self):
        try:
            if self.last!=self.saved and self.last!=self.backed and not self.paused:
                save_project(self.project,self.datasets,RUNTIME/'backups'/('Plota_'+stamp()+'.json'))
                self.backed=self.last;self.status_var.set('已自动备份 · 项目菜单可恢复')
        except Exception as e:self.status_var.set('备份失败 '+str(e))
        finally:self.after(90000,self.auto)
    def recover(self):
        p=filedialog.askopenfilename(parent=self,initialdir=str(RUNTIME/'backups'),filetypes=[('自动备份','*.json')])
        if p:self.open_from(p,True)
    def open_from(self,path,recovery=False):
        if not self.confirm():return
        path=Path(path);self.paused=True
        try:super().open_from(path)
        finally:self.paused=False
        demo=path.is_relative_to(RESOURCE/'assets')
        self.reset(None if recovery or demo else path)
        if not (demo or recovery):self.remember(path)
        if recovery:self.saved=None;self.caption()
    def load_demo(self):
        if not self.confirm():return
        self.paused=True
        try:super().load_demo()
        except Exception:
            self.restore(self.current);raise
        finally:self.paused=False
        self.reset(None)
    def preview(self,paths):
        out=[]
        for path in paths:
            win=Preview(self,Path(path));self.wait_window(win)
            if not win.result:return []
            folder=RUNTIME/'imported'/stamp();folder.mkdir(parents=True)
            src=folder/Path(path).name;shutil.copy2(path,src)
            for ds in win.result:ds.source=str(src)
            out.extend(win.result)
        return out
    def preview_import(self,paths):
        rows=self.preview(paths)
        if rows:
            self.datasets.update({d.id:d for d in rows});self.sync_datasets(rows[0].id)
            self._show_editor();self.record();self.status_var.set(f'导入 {len(rows)} 个数据集 · 右键图形可标注，单击曲线可查原始行')
    def ask(self,title,tip,value=''):
        return simpledialog.askstring(title,tip,initialvalue=value,parent=self)
    def formula(self):
        ds=self.selected_dataset()
        name=self.ask('新建公式列','新列名')
        if not name:return
        if name in ds.frame:raise ValueError('列名已存在。')
        expr=self.ask('计算公式','示例  [Temp] - 273.15   或   sqrt([X]^2 + [Y]^2)\n可用列  '+', '.join(ds.frame.columns[:12]))
        if not expr:return
        clone=copy.copy(ds);clone.frame=ds.frame.copy();clone.frame[name]=calculate(ds.frame,expr)
        clone.meta=copy.deepcopy(ds.meta);clone.meta.setdefault('formulas',{})[name]=expr
        self.datasets[ds.id]=clone;self.sync_datasets(ds.id);self.record()
        self.status_var.set('已计算 '+name+' = '+expr)


    @property
    def panel(self):return self.project['panels'][self.panel_index]
    def change(self,**changes):
        old=self.snapshot();self.panel.update(changes)
        try:self.refresh()
        except Exception:self.restore(old);raise
        self.sync_panels()
    def options(self):
        if self.layer_index is None:raise ValueError('请先选中一条折线或散点图层。')
        idx=self.layer_index
        layers=copy.deepcopy(self.panel['layers']);l=layers[idx]
        if l['kind'] not in ('line','scatter'):raise ValueError('分析及右轴适用于折线或散点。')
        w=tk.Toplevel(self);w.transient(self);w.title('曲线设置   /   '+l['label']);w.grab_set()
        f=ttk.Frame(w,padding=18);f.pack()
        opts={}
        for j,(key,label,val) in enumerate([('smooth','移动平均窗口（奇数，1 关闭）',1),('stride','每隔几行取一点（1 保留全部）',1),('peaks','最高局部峰标注数（0 关闭）',0),('right_label','右轴标题',self.panel.get('right_label','')),('right_lim','右轴范围（下限,上限）',','.join(map(str,self.panel.get('right_lim') or [])))]):
            ttk.Label(f,text=label).grid(row=j,column=0,sticky='w',pady=5)
            opts[key]=tk.StringVar(value=l.get(key,val));ttk.Entry(f,textvariable=opts[key],width=20).grid(row=j,column=1)
        right=tk.BooleanVar(value=l.get('right',False))
        ttk.Checkbutton(f,text='此图层使用右 Y 轴',variable=right).grid(row=5,column=0,sticky='w')
        ttk.Label(f,text='先平滑，再抽稀。拟合与峰值使用处理后的点。').grid(row=6,columnspan=2,pady=9)
        def apply():
            import engine
            for k in ('smooth','stride','peaks'):l[k]=int(opts[k].get())
            if not 0<=l['peaks']<=100:raise ValueError('峰数范围为 0–100。')
            l['right']=right.get()
            self.change(layers=layers,right_label=opts['right_label'].get(),right_lim=engine._bounds(opts['right_lim'].get(),'右轴'))
            self.sync_layers(idx);w.destroy()
        ttk.Button(f,text='应用',style='Accent.TButton',command=self.safe(apply)).grid(row=7,column=1,sticky='e')
    def nums(self,title,tip,n,initial=''):
        raw=self.ask(title,tip,initial)
        if not raw:return
        v=[float(i) for i in re.split('[,， ]+',raw.strip())]
        if len(v)!=n or not np.isfinite(v).all():raise ValueError('请输入 '+str(n)+' 个用逗号分隔的有限数值。')
        return v
    def gap(self):
        v=self.nums('Y 轴断轴','省略的区间下限,上限',2)
        if v:self.change(gap=v)
    def zoom(self):
        v=self.nums('局部放大','X 下限, X 上限, Y 下限, Y 上限',4)
        if not v:return
        if v[0]>=v[1] or v[2]>=v[3] or (self.panel['xlog'] and v[0]<=0) or (self.panel['ylog'] and v[2]<=0):raise ValueError('请检查放大范围。')
        self.change(zoom=v)
    def mark_commands(self,xy=None):
        return [(name,lambda k=k:self.mark(k,xy)) for k,name in [('text','箭头与文字…'),('x','垂直参考线…'),('y','水平参考线…'),('xs','X 阴影区间…'),('ys','Y 阴影区间…'),('sig','显著性标注…')]]+[('清除本图标注',lambda:self.change(marks=[]))]
    def mark(self,k,xy):
        default=''
        if xy and k in ('x','y','text'):default=','.join(f'{z:.8g}' for z in (xy if k=='text' else [xy[int(k=='y')]]))
        tip={'x':'X 位置','y':'Y 位置','text':'箭头位置 X,Y','sig':'两组 X 坐标, 标注高度 Y（共 3 个数）'}.get(k,'区间下限,上限')
        v=self.nums('图形标注 · 主轴',tip,1 if k in ('x','y') else 3 if k=='sig' else 2,default)
        if not v:return
        t=''
        if k in ('sig','text'):
            t=self.ask('标签','输入已有检验结果，如 p = 0.032 或 *（不自动做检验）' if k=='sig' else '输入标注文字')
            if not t:return
        self.change(marks=self.panel.get('marks',[])+[dict(kind=k,v=v,text=t)])
    def press(self,e):
        if self.toolbar.mode or not e.inaxes:return
        ax=e.inaxes
        if not hasattr(ax,'_panel'):return
        if self.panel_index!=ax._panel:
            self.panel_index=ax._panel;self.sync_panels()
        if e.button==3:
            main=next(a for a in self.figure.axes if getattr(a,'_panel',None)==ax._panel)
            xy=main.transData.inverted().transform((e.x,e.y))
            menu=tk.Menu(self,tearoff=False)
            for name,fn in self.mark_commands(xy)+[('局部放大…',self.zoom),('Y 轴断轴…',self.gap)]:
                menu.add_command(label=name,command=self.safe(fn))
            if hasattr(self,'add_delete_item'):
                menu.add_separator()
                self.add_delete_item(menu,ax._panel)
            try:menu.tk_popup(*self.winfo_pointerxy())
            finally:menu.grab_release()
        elif e.button==1 and ax.legend_ and ax.legend_.contains(e)[0]:
            b=ax.legend_.get_window_extent()
            self.drag=(ax,e.x-b.x0,e.y-b.y0)
    def motion(self,e):
        if not self.drag:return
        ax,dx,dy=self.drag
        loc=ax.transAxes.inverted().transform((e.x-dx,e.y-dy))
        ax.legend_.set_loc(tuple(loc));self.canvas.draw_idle()
    def release(self,e):
        if self.drag:
            ax,dx,dy=self.drag;self.drag=None
            self.panel['legend_xy']=list(map(float,ax.transAxes.inverted().transform((e.x-dx,e.y-dy))))
            self.refresh()
    def pick(self,e):
        if e.mouseevent.button!=1 or self.toolbar.mode or not hasattr(e.artist,'_source') or not len(e.ind):return
        artist=e.artist;key,rows=artist._source;ds=self.datasets[key]
        if artist.axes.legend_ and artist.axes.legend_.contains(e.mouseevent)[0]:return
        pts=artist.get_offsets() if hasattr(artist,'get_offsets') else artist.get_xydata()
        delta=artist.axes.transData.transform(pts[e.ind])-[e.mouseevent.x,e.mouseevent.y]
        j=e.ind[np.argmin(np.sum(delta**2,axis=1))];r=int(rows[j]);x,y=pts[j]
        msg=f'{ds.name}  ·  数据行 {r+1}  ·  X {x:.8g}   Y {y:.8g}'
        self.status_var.set(msg)
        if not getattr(self,'inspector',None) or not self.inspector.winfo_exists():
            self.inspector=tk.Toplevel(self);self.inspector.title('原始数据行');self.inspector.geometry('440x280')
            self.inspect_text=tk.Text(self.inspector,wrap='word',padx=12,pady=12,font=('Microsoft YaHei UI',10));self.inspect_text.pack(fill='both',expand=True)
        self.inspect_text.config(state='normal');self.inspect_text.delete('1.0','end')
        self.inspect_text.insert('end',msg+'\n\n'+'\n'.join(f'{k}    {v}' for k,v in ds.frame.iloc[r].items()))
        self.inspect_text.config(state='disabled');self.inspector.lift()


    def template(self):
        ids={l['dataset'] for p in self.project['panels'] for l in p['layers']}
        if len(ids)!=1:raise ValueError('模板支持一个数据集的多图层、多子图，请选择同一数据源。')
        return dict(format='PlotaTemplate1',project=self.project,formulas=self.datasets[next(iter(ids))].meta.get('formulas',{}))
    def template_save(self):
        t=self.template()
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.plotat',filetypes=[('Plota 模板','*.plotat')])
        if path:
            with open(path,'x',encoding='utf8') as f:json.dump(t,f,ensure_ascii=False,indent=2)
            self.status_var.set('已保存模板 '+path)
    def read_template(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[('Plota 模板','*.plotat')])
        if path:
            t=json.loads(Path(path).read_text('utf8'))
            if t.get('format')!='PlotaTemplate1':raise ValueError('模板格式错误。')
            return t
    def mapped(self,t,ds):
        project=copy.deepcopy(t['project']);d=copy.copy(ds)
        if t.get('formulas'):
            d.frame=ds.frame.copy();d.meta=copy.deepcopy(ds.meta)
            for col,expr in t['formulas'].items():
                if col in d.frame and d.meta.get('formulas',{}).get(col)!=expr:raise ValueError('公式与原列重名 '+col)
                d.frame[col]=calculate(d.frame,expr);d.meta.setdefault('formulas',{})[col]=expr
        for p in project['panels']:
            for l in p['layers']:l['dataset']=d.id
        return project,d
    def template_apply(self):
        ds=self.selected_dataset();t=self.read_template()
        if t:
            p,d=self.mapped(t,ds);render_project(p,{d.id:d})
            self.datasets[d.id]=d;self.project=p;self.panel_index=0
            self.sync_datasets(d.id);self.sync_global();self.sync_panels();self.refresh()
    def batch(self):
        mode=messagebox.askyesnocancel('选择模板','是 · 使用当前图形\n否 · 打开已有模板',parent=self)
        if mode is None:return
        t=self.template() if mode else self.read_template()
        if not t:return
        paths=filedialog.askopenfilenames(parent=self,title='选择同列名数据文件',filetypes=[('数据',' '.join('*'+ext for ext in SUPPORTED_EXTENSIONS))])
        if not paths:return
        parent=filedialog.askdirectory(parent=self,title='批量输出目录')
        if not parent:return
        root=Path(parent)/('Plota_batch_'+stamp());root.mkdir()
        log=[];count=0
        for j,path in enumerate(paths,1):
            self.status_var.set(f'批量绘图 {j} / {len(paths)}   {Path(path).name}');self.update_idletasks()
            try:
                path=Path(path)
                kwargs=dict(header=self.header_var.get(),delimiter=self.delim_var.get(),skiprows=int(self.skip_var.get()),encoding=self.encoding_var.get())
                if path.suffix.lower() in ('.xlsx','.xls','.xlsm','.ods'):
                    with pd.ExcelFile(path) as wb:sheets=wb.sheet_names
                else:sheets=[None]
                for sheet in sheets:
                    try:items=load_file(path,sheet=sheet,**kwargs)
                    except Exception as e:log.append(f'失败 {path.name} {sheet or ""}  {e}');continue
                    for ds in items:
                        try:
                            p,d=self.mapped(t,ds);dest=root/f'{len(log)+1:04d}_{path.stem}'
                            export_bundle(p,{d.id:d},dest);count+=1;log.append(f'成功 {ds.name} → {dest.name}')
                        except Exception as e:log.append(f'失败 {ds.name}  {e}')
            except Exception as e:log.append(f'失败 {path}  {e}')
            (root/'批量记录.txt').write_text('\n'.join(log),encoding='utf8')
        messagebox.showinfo('批量绘图',f'成功 {count}，失败 {len(log)-count}\n详见 {root}',parent=self)

def verify(a,root):
    # 使用内置样本验证绘图、交互、撤销、项目重开和模板映射。
    import engine
    from matplotlib.backend_bases import MouseEvent
    root.mkdir(parents=True,exist_ok=True)
    checks=[]
    try:
        a.load_demo();checks.append('demo')
        mixed=root/'分类 无表头.csv';mixed.write_text('A,12\nB,13\nC,14','utf8')
        assert len(load_file(mixed,preview=True)[0].frame)==3;checks.append('header')
        x=np.linspace(1,10,101)
        ds=dataio._dataset(root/'input.csv',pd.DataFrame(dict(x=x,y=2+4*np.exp(-.5*((x-5)/1.2)**2),z=x*100)))
        ds.frame.to_csv(root/'input.csv',index=False)
        a.datasets={ds.id:ds};a.project=new_project();a.panel_index=0
        l=new_layer(ds.id,'x','y');l.update(smooth=3,stride=2,peaks=2,fit='gauss')
        a.panel['layers']=[l];a.sync_datasets();a.sync_global();a.sync_panels();a.refresh()
        a.change(zoom=[3,6,3,7],marks=[dict(kind='sig',v=[3,6,6.3],text='*'),dict(kind='xs',v=[2,3])])
        a.travel(False);assert not a.panel.get('zoom');a.travel(True);assert a.panel.get('zoom')
        checks.append('history')
        a.canvas.draw();ax=a.figure.axes[0];box=ax.legend_.get_window_extent()
        for name,offset,fn in [('button_press_event',0,a.press),('motion_notify_event',-10,a.motion),('button_release_event',-10,a.release)]:
            fn(MouseEvent(name,a.canvas,box.x0+12+offset,box.y0+10,button=1))
        assert a.panel.get('legend_xy');checks.append('legend')
        line=a.figure.axes[0].lines[0]
        assert line._source[1][4]==8
        pt=line.axes.transData.transform(line.get_xydata()[4])
        a.pick(SimpleNamespace(mouseevent=MouseEvent('button_press_event',a.canvas,*pt,button=1),artist=line,ind=[4]))
        assert '数据行 9' in a.status_var.get();a.inspector.destroy();checks.append('point')
        a.save_to(root/'sample.json');a.saved=a.last;a.open_from(root/'sample.json')
        a.export_to(root/'bundle');checks.append('reopen_export')
        a.change(zoom=None,marks=[],gap=[3,4]);assert len(a.figure.axes)==2
        a.change(gap=None,layers=[l,dict(new_layer(ds.id,'x','z'),right=True)])
        assert len(a.figure.axes)==2
        p,d=a.mapped(a.template(),ds);render_project(p,{d.id:d});checks.append('gap_dual_template')
        for kind,y in [('exp',np.exp(x*.3)),('power',x**1.7),('gauss',ds.frame.y.to_numpy()),('logistic',1/(1+np.exp(5-x)))]:
            score=engine._nonlinear(x,y,kind)[-1];assert score>.999,score
        assert np.allclose(calculate(ds.frame,'[x]*100'),ds.frame.z);checks.append('fits_formula')
        w=Preview(a,root/'input.csv');w.update();assert len(w.tree.get_children())==20
        w.accept();assert len(w.result[0].frame)==101;checks.append('preview')
        a.auto();assert a.backed==a.last;checks.append('backup')
    except Exception:checks.append(traceback.format_exc())
    finally:
        (root/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
        a.destroy()

if __name__=='__main__':
    ui=Studio()
    if '--verify' in sys.argv:ui.after(350,lambda:verify(ui,Path(sys.argv[-1])))
    elif '--demo' in sys.argv:ui.after(200,ui.safe(ui.load_demo))
    elif '--smoke' in sys.argv:
        ui.preview_import=ui.import_paths;ui.confirm=lambda:True
        ui.after(350,lambda:ui.smoke(Path(sys.argv[-1])))
    ui.mainloop()


