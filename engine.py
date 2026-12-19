"""Deterministic figure rendering; embedded verbatim in exported plot.py."""
from __future__ import annotations
from functools import lru_cache
import math
import string

import numpy as np
from matplotlib.figure import Figure
from matplotlib import rc_context
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, to_rgba

PLOT_NAMES={'折线':'line','散点':'scatter','阶梯图':'step','面积图':'area','柱状图':'bar','横向柱状图':'barh',
            '误差棒':'errorbar','误差带':'band','气泡图':'bubble','直方图':'hist','核密度':'kde','累计分布':'ecdf',
            '箱线图':'box','小提琴图':'violin','森林图':'forest','六边形密度':'hexbin','相关矩阵':'correlation',
            '雨云图':'raincloud','山脊图':'ridgeline',
            '配对点图':'paired','分组散点图':'strip','均值与置信区间':'mean_ci',
            '堆叠柱状图':'stack_bar','百分比堆叠柱状图':'stack_percent','堆叠面积图':'stack_area',
            '矩阵热力图':'matrix_heatmap','矩阵等高线':'matrix_contour'}


def palette_colors(project):
    colors=project.get('palette_colors',[])
    if not isinstance(colors,list) or len(colors)>256:raise ValueError('配色须为最多256个颜色的列表。')
    try:
        for color in colors:to_rgba(color)
    except (ValueError,TypeError):raise ValueError('配色包含无效颜色。')
    return colors


def layer_cmap(layer,project):
    if layer.get('cmap')=='图库渐变':
        colors=layer.get('cmap_colors') or project.get('palette_gradient') or palette_colors(project)
        if len(colors)<2:raise ValueError('图库渐变至少需要两种颜色，请先在配色库中选取。')
        return LinearSegmentedColormap.from_list('PlotaGallery',colors,N=256)
    return layer.get('cmap','viridis')


# Vendored SciencePlots settings (MIT), pinned upstream provenance in assets/scienceplots.
# Dictionaries are embedded so exported scripts need no SciencePlots installation.
SCIENCEPLOTS_LICENSE = 'MIT License\n\nCopyright (c) 2018 John Garrett\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\nof this software and associated documentation files (the "Software"), to deal\nin the Software without restriction, including without limitation the rights\nto use, copy, modify, merge, publish, distribute, sublicense, and/or sell\ncopies of the Software, and to permit persons to whom the Software is\nfurnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all\ncopies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\nIMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\nFITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\nAUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\nLIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\nOUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\nSOFTWARE.'
_SCIENCEPLOTS = {'science': {'axes.linewidth': 0.5,
             'axes.prop_cycle': [{'color': '#0C5DA5'},
                                 {'color': '#00B945'},
                                 {'color': '#FF9500'},
                                 {'color': '#FF2C00'},
                                 {'color': '#845B97'},
                                 {'color': '#474747'},
                                 {'color': '#9e9e9e'}],
             'figure.figsize': [3.5, 2.625],
             'font.family': ['serif'],
             'grid.linewidth': 0.5,
             'legend.frameon': False,
             'lines.linewidth': 1.0,
             'mathtext.fontset': 'dejavuserif',
             'savefig.bbox': 'tight',
             'savefig.pad_inches': 0.05,
             'text.latex.preamble': '\\usepackage{amsmath} \\usepackage{amssymb}',
             'text.usetex': True,
             'xtick.direction': 'in',
             'xtick.major.size': 3.0,
             'xtick.major.width': 0.5,
             'xtick.minor.size': 1.5,
             'xtick.minor.visible': True,
             'xtick.minor.width': 0.5,
             'xtick.top': True,
             'ytick.direction': 'in',
             'ytick.major.size': 3.0,
             'ytick.major.width': 0.5,
             'ytick.minor.size': 1.5,
             'ytick.minor.visible': True,
             'ytick.minor.width': 0.5,
             'ytick.right': True},
 'ieee': {'axes.prop_cycle': [{'color': 'k', 'linestyle': '-'},
                              {'color': 'r', 'linestyle': '--'},
                              {'color': 'b', 'linestyle': ':'},
                              {'color': 'g', 'linestyle': '-.'}],
          'figure.dpi': 600.0,
          'figure.figsize': [3.3, 2.5],
          'font.family': ['serif'],
          'font.serif': ['Times'],
          'font.size': 8.0},
 'nature': {'axes.labelsize': 7.0,
            'axes.linewidth': 0.5,
            'figure.figsize': [3.3, 2.5],
            'font.family': ['sans-serif'],
            'font.sans-serif': ['DejaVu Sans',
                                'Arial',
                                'Helvetica',
                                'Lucida Grande',
                                'Verdana',
                                'Geneva',
                                'Lucid',
                                'Avant Garde',
                                'sans-serif'],
            'font.size': 7.0,
            'grid.linewidth': 0.5,
            'legend.fontsize': 7.0,
            'lines.linewidth': 1.0,
            'lines.markersize': 3.0,
            'mathtext.fontset': 'dejavusans',
            'text.latex.preamble': '\\usepackage{amsmath} \\usepackage{amssymb} \\usepackage{sfmath}',
            'xtick.labelsize': 7.0,
            'ytick.labelsize': 7.0},
 'bright': {'axes.prop_cycle': [{'color': '#4477AA'},
                                {'color': '#EE6677'},
                                {'color': '#228833'},
                                {'color': '#CCBB44'},
                                {'color': '#66CCEE'},
                                {'color': '#AA3377'},
                                {'color': '#BBBBBB'}]},
 'no-latex': {'axes.formatter.use_mathtext': True,
              'font.family': ['serif'],
              'font.serif': ['STIXGeneral'],
              'mathtext.fontset': 'cm',
              'text.usetex': False}}
STYLE_NAMES = {'Science': 'science', 'IEEE': 'ieee', 'Nature': 'nature', 'Bright': 'bright', '经典': 'classic'}


def style_rc(project):
    name = project.get('style', 'classic')
    if name not in STYLE_NAMES.values():
        raise ValueError('未知绘图风格，请重新选择。')
    params = {}
    if name != 'classic':
        params.update(_SCIENCEPLOTS['science'])
        if name != 'science':
            params.update(_SCIENCEPLOTS[name])
        # Portable MathText rendering; no external TeX installation required.
        params.update(_SCIENCEPLOTS['no-latex'])
        if name == 'nature':
            params.update({'font.family': ['sans-serif'], 'mathtext.fontset': 'dejavusans'})
        if 'axes.prop_cycle' in params:
            # Cycles are applied to layers explicitly, preserving manual edits.
            params.pop('axes.prop_cycle')
        base_size = float(params.get('font.size', 10))
        for key in ('axes.labelsize', 'xtick.labelsize', 'ytick.labelsize', 'legend.fontsize'):
            if isinstance(params.get(key), (float, int)):
                params[key] *= float(project['fontsize']) / base_size
    else:
        params['axes.linewidth'] = .8
    font = project.get('font', '自动')
    if font != '自动':
        params['font.family'] = [font, 'Microsoft YaHei', 'DejaVu Sans']
    elif name == 'classic':
        params['font.family'] = ['DejaVu Sans', 'Microsoft YaHei']
    else:
        family = params.get('font.family', ['serif'])
        family = family[0] if isinstance(family, list) else family
        candidates = params.get('font.' + family, [])
        available = {item.name.casefold() for item in font_manager.fontManager.ttflist}
        params['font.family'] = [name for name in list(candidates) + ['Microsoft YaHei', 'DejaVu Sans']
                                 if name.casefold() in available]
    params.update({'font.size': float(project['fontsize']), 'axes.unicode_minus': False,
                   'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.fonttype': 'none',
                   'text.usetex': False, 'savefig.bbox': None, 'savefig.pad_inches': 0})
    return params


def layer_style(project, index):
    name = project.get('style', 'classic')
    if name == 'classic':
        cycle = [{'color': c} for c in ['#2563eb', '#e67e22', '#0d9488', '#9333ea', '#dc2626', '#475569']]
    else:
        if name not in STYLE_NAMES.values():
            raise ValueError('未知绘图风格，请重新选择。')
        cycle = _SCIENCEPLOTS.get(name, {}).get('axes.prop_cycle', _SCIENCEPLOTS['science']['axes.prop_cycle'])
    item = cycle[index % len(cycle)]
    colors=palette_colors(project)
    return dict(color=colors[index%len(colors)] if colors else item['color'], linestyle=item.get('linestyle', '-'), linewidth=1.5 if name == 'classic' else 1.)


def new_layer(dataset_id, x, y):
    return dict(dataset=dataset_id,x=x,y=y,label=y,kind='line',color='#2563eb',linewidth=1.5,
                marker='',markersize=4,linestyle='-',cmap='viridis',bins=40,fit='none',
                xerr='',yerr='',size='',alpha=.8,width=.8,density=False)


def new_panel():
    return dict(row=0,col=0,rowspan=1,colspan=1,title='',xlabel='',ylabel='',xlim='',ylim='',
                xlog=False,ylog=False,grid=False,legend=True,letter=True,sharex=False,sharey=False,clim='',layers=[])


def new_project():
    return dict(version=1,width_mm=180,height_mm=135,aspect_ratio='4:3',dpi=300,font='自动',fontsize=10,style='science',
                rows=1,cols=1,panels=[new_panel()])


def dimensions_for_ratio(width,height,ratio):
    width=float(width)
    if ratio=='custom':
        return width,float(height)
    values={'16:9':16/9,'1:1':1.,'4:3':4/3}
    if ratio not in values:
        raise ValueError('请选择16:9、1:1、4:3或自定义比例。')
    return width,width/values[ratio]


def ratio_for_dimensions(width,height):
    width,height=float(width),float(height)
    for name,ratio in [('16:9',16/9),('1:1',1.),('4:3',4/3)]:
        if math.isclose(width/height,ratio,rel_tol=1e-7):
            return name
    return 'custom'


def _bounds(value, name):
    if value in ('',None):
        return None
    try:
        nums = [float(t.strip()) for t in str(value).replace('，',',').split(',')]
        if len(nums) != 2 or not all(math.isfinite(n) for n in nums) or nums[0] >= nums[1]:
            raise ValueError()
    except (ValueError,TypeError):
        raise ValueError(f'{name}必须为递增的两个有限数，例如 0,100。')
    return nums


def _validate_layout(project):
    rows,cols = int(project['rows']),int(project['cols'])
    if not (1 <= rows <= 10 and 1 <= cols <= 10):
        raise ValueError('子图行列数须为1到10。')
    if len(project['panels']) > 26 or not project['panels']:
        raise ValueError('子图数量须为1到26。')
    occupied = set()
    for p in project['panels']:
        r,c,rs,cs = [int(p[k]) for k in ('row','col','rowspan','colspan')]
        if r < 0 or c < 0 or rs < 1 or cs < 1 or r+rs > rows or c+cs > cols:
            raise ValueError('子图位置或跨度超出布局范围。位置从0开始。')
        cells={(i,j) for i in range(r,r+rs) for j in range(c,c+cs)}
        if occupied & cells:
            raise ValueError('子图布局重叠，请修改行列位置或跨度。')
        occupied |= cells
    for name in ('x','y'):
        group=[project['panels'][0]]+[p for p in project['panels'][1:] if p.get('share'+name)]
        if len(group)>1:
            if len({bool(p[name+'log']) for p in group})>1:
                raise ValueError(f'共享{name.upper()}轴的子图必须使用一致的对数坐标设置。')
            bounds=[_bounds(p[name+'lim'],name.upper()+'轴范围') for p in group]
            explicit={tuple(b) for b in bounds if b is not None}
            if len(explicit)>1:
                raise ValueError(f'共享{name.upper()}轴的子图范围冲突，请统一范围。')
    return rows,cols


def _curve(ax, layer, dataset, panel):
    f = dataset.frame
    x,y = layer['x'],layer['y']
    if x not in f or y not in f:
        raise ValueError(f'数据列不存在：{x} / {y}')
    xv,yv = _values(f,x),_values(f,y)
    if layer.get('raw'):
        ax.plot(xv,yv,color='#b7bdc3',lw=.75,alpha=.8,label='_raw')
    if layer.get('guide'):
        valid=np.isfinite(xv)&np.isfinite(yv)
        if valid.any():ax.axhline(float(np.mean(yv[valid])),ls='--',color='#646a70',lw=.9,label='_mean')
    xv,yv,source_rows=_processed(xv,yv,layer)
    finite=np.isfinite(xv)&np.isfinite(yv)
    if not finite.any():
        raise ValueError('所选曲线没有有限数值点。')
    if (panel['xlog'] and np.any(xv[finite]<=0)) or (panel['ylog'] and np.any(yv[finite]<=0)):
        raise ValueError('对数坐标的数据必须大于0；请先清理数据或关闭对数坐标。')
    alpha=float(layer.get('alpha',1.))
    if not 0<alpha<=1:raise ValueError('透明度须大于0且不超过1。')
    style=dict(color=layer['color'],label=layer['label'],alpha=alpha)
    ms=float(layer['markersize'])
    lw=float(layer['linewidth'])
    if ms<=0 or lw<=0:
        raise ValueError('线宽与标记大小须大于0。')
    # Keep NaN gaps in line plots; do not connect across missing points.
    if layer['kind']=='scatter':
        ax.scatter(xv[finite],yv[finite],s=ms**2,marker=layer['marker'] or 'o',**style)
    elif layer['kind']=='line':
        xv=xv.copy(); yv=yv.copy()
        xv[~finite]=np.nan; yv[~finite]=np.nan
        ax.plot(xv,yv,linewidth=lw,linestyle=layer['linestyle'],marker=layer['marker'] or None,markersize=ms,**style)
    else:
        raise ValueError('未知曲线类型。')
    dots=layer['kind']=='scatter'
    artist=ax.collections[-1] if dots else ax.lines[-1]
    artist._source=(layer['dataset'],source_rows[finite] if dots else source_rows)
    artist._layer_no=next((i for i,l in enumerate(panel['layers']) if l is layer),None)
    artist.set_picker(5)
    n=int(layer.get('peaks',0))
    if n:
        ids=np.flatnonzero((yv[1:-1]>yv[:-2])&(yv[1:-1]>=yv[2:])&finite[1:-1])+1
        for j in ids[np.argsort(-yv[ids])[:n]]:
            ax.annotate(f'{xv[j]:.5g}, {yv[j]:.5g}',(xv[j],yv[j]),xytext=(0,7),textcoords='offset points',ha='center',fontsize=8)
    fit=layer.get('fit','none')
    if fit in ('exp','power','gauss','logistic'):
        xx,yy,r2=_nonlinear(xv[finite],yv[finite],fit)
        if panel['ylog'] and np.min(yy)<=0:raise ValueError('拟合曲线超出对数轴。')
        ax.plot(xx,yy,'--',color=layer['color'],lw=lw,label=f'{layer["label"]} fit: {fit} R²={r2:.4f}')
        return x,y
    if fit != 'none':
        degree={'linear':1,'quadratic':2}.get(fit)
        if degree is None:
            raise ValueError('拟合仅支持线性或二次多项式。')
        xf,yf=xv[finite],yv[finite]
        if len(xf)<degree+1 or len(np.unique(xf))<degree+1:
            raise ValueError('拟合所需的不同X值不足。')
        coeff=np.polyfit(xf,yf,degree)
        residual=((yf-np.polyval(coeff,xf))**2).sum()
        total=((yf-yf.mean())**2).sum()
        score=1-residual/total if total>0 else float('nan')
        xx=np.linspace(xf.min(),xf.max(),250)
        eq='; '.join(f'a{degree-i}={v:.4g}' for i,v in enumerate(coeff))
        predicted=np.polyval(coeff,xx)
        if panel['ylog'] and (predicted<=0).any():
            raise ValueError('拟合曲线包含非正值，无法完整显示在对数Y轴；请选择其他模型或线性坐标。')
        ax.plot(xx,predicted,'--',color=layer['color'],linewidth=lw,
                label=f'{layer["label"]} fit: {eq}; R²={score:.4f}')
    return x,y


def _matrix(ax,layer,dataset,panel,fig):
    f=dataset.frame
    # Optional ranges are zero-based Python half-open intervals.
    def endpoint(key):
        value=layer.get(key,'')
        return None if value in ('',None) else int(value)
    z=f.iloc[slice(endpoint('row_start'),endpoint('row_end')),slice(endpoint('col_start'),endpoint('col_end'))].to_numpy(dtype=float)
    if z.ndim!=2 or min(z.shape)<2 or not np.isfinite(z).any():
        raise ValueError('二维图至少需要2×2的数值矩阵，请选择正确的数据区域。')
    limits=_bounds(panel.get('clim',''),'颜色范围')
    opts=dict(cmap=layer_cmap(layer,panel.get('_project',{})))
    if limits:
        opts.update(vmin=limits[0],vmax=limits[1])
    if layer['kind']=='matrix_heatmap':
        artist=ax.imshow(np.ma.masked_invalid(z),origin='lower',aspect='auto',interpolation='nearest',**opts)
    else:
        levels=int(layer.get('bins',40))
        if not 2<=levels<=200:
            raise ValueError('等高线级数须为2到200。')
        if limits:
            levels=np.linspace(*limits,levels)
        artist=ax.contourf(np.ma.masked_invalid(z),levels=levels,**opts)
    cb=fig.colorbar(artist,ax=ax,pad=.025)
    cb.set_label(layer.get('label','') or 'Value')
    return 'Column index','Row index'


def _values(frame,key):
    if key not in frame:raise ValueError('数据列不存在：'+str(key))
    if any(isinstance(value,(str,bytes)) for value in frame[key].to_numpy(dtype=object)):
        raise ValueError('请选择数值列，当前列是分类/文本：'+str(key))
    try:return frame[key].to_numpy(dtype=float)
    except (ValueError,TypeError):raise ValueError('数值列含分类/文本，请重新选择或清理：'+str(key))


def _extra_plot(ax,layer,dataset,panel,fig,project,position=0,group_index=0,group_count=1,categories=None):
    f=dataset.frame;kind=layer['kind'];color=layer['color'];label=layer['label']
    if layer.get('fit','none')!='none':raise ValueError('拟合仅适用于折线和散点图。')
    alpha=float(layer.get('alpha',.8));lw=float(layer['linewidth']);ms=float(layer['markersize'])
    if not 0<alpha<=1 or lw<=0 or ms<=0:raise ValueError('透明度须大于0且不超过1，线宽和标记大小须大于0。')
    bins=int(layer.get('bins',40))
    if not 2<=bins<=200:raise ValueError('分箱/等高线级数须为2至200。')
    if kind=='correlation':
        columns=[];values=[]
        for name in f.columns:
            try:a=_values(f,name)
            except ValueError:continue
            if np.isfinite(a).any():columns.append(str(name));values.append(a)
        if len(values)<2:raise ValueError('相关矩阵至少需要两列数值。')
        n=len(values);corr=np.full((n,n),np.nan)
        for i in range(n):
            for j in range(i,n):
                valid=np.isfinite(values[i])&np.isfinite(values[j])
                a,b=values[i][valid],values[j][valid]
                if len(a)>=2 and np.std(a)>0 and np.std(b)>0:corr[i,j]=corr[j,i]=np.corrcoef(a,b)[0,1]
        bounds=_bounds(panel.get('clim',''),'颜色范围') or [-1,1]
        cmap=layer_cmap(layer,project) if layer.get('cmap')=='图库渐变' else 'coolwarm'
        image=ax.imshow(np.ma.masked_invalid(corr),vmin=bounds[0],vmax=bounds[1],cmap=cmap,origin='lower')
        ax.set_xticks(range(n),columns,rotation=45,ha='right');ax.set_yticks(range(n),columns)
        if n<=12:
            for i in range(n):
                for j in range(n):
                    if np.isfinite(corr[i,j]):
                        rgb=image.cmap(image.norm(corr[i,j]))[:3]
                        foreground='white' if np.dot(rgb,[.2126,.7152,.0722])<.5 else 'black'
                        ax.text(j,i,f'{corr[i,j]:.2f}',ha='center',va='center',color=foreground,fontsize=max(5,float(project['fontsize'])-2))
        fig.colorbar(image,ax=ax,pad=.025).set_label('Pearson r')
        return 'Variables','Variables'
    distribution=kind in ('hist','kde','ecdf','box','violin')
    y=_values(f,layer['y']) if kind!='forest' else _values(f,layer['x'])
    if distribution:
        y=y[np.isfinite(y)]
        if not len(y):raise ValueError('分布图没有有限数值。')
        if panel['xlog'] and kind not in ('box','violin') and np.any(y<=0):raise ValueError('对数横轴样本必须大于0。')
        if kind=='hist':
            ax.hist(y,bins=bins,color=color,label=label,alpha=alpha,density=bool(layer.get('density',False)),edgecolor='white',linewidth=.4)
            return layer['y'],'Density' if layer.get('density') else 'Count'
        if kind=='kde':
            if len(y)<2 or np.std(y,ddof=1)==0:raise ValueError('核密度至少需要两个不同的样本值。')
            bandwidth=1.06*np.std(y,ddof=1)*len(y)**(-.2)
            xx=np.linspace(y.min()-3*bandwidth,y.max()+3*bandwidth,512)
            if panel['xlog']:xx=np.geomspace(max(y.min()/2,np.finfo(float).tiny),y.max()+3*bandwidth,512)
            density=np.zeros(len(xx))
            for start in range(0,len(y),2048):density+=np.exp(-.5*((xx[:,None]-y[start:start+2048])/bandwidth)**2).sum(axis=1)
            density/=len(y)*bandwidth*np.sqrt(2*np.pi)
            ax.plot(xx,density,color=color,lw=lw,label=label)
            if not panel['ylog']:ax.fill_between(xx,0,density,color=color,alpha=min(alpha,.25))
            return layer['y'],'Density'
        if kind=='ecdf':
            yy=np.arange(1,len(y)+1)/len(y)
            ax.step(np.sort(y),yy,where='post',color=color,lw=lw,label=label)
            return layer['y'],'Cumulative probability'
        if panel['xlog']:raise ValueError('箱线/小提琴的类别轴不支持对数。')
        if panel['ylog'] and np.any(y<=0):raise ValueError('对数轴的分布样本必须大于0。')
        x=position+1
        if kind=='box':
            artists=ax.boxplot([y],positions=[x],widths=.6,patch_artist=True,manage_ticks=False)
            for patch in artists['boxes']:patch.set(facecolor=color,alpha=alpha,label=label)
        else:
            if len(y)<2 or np.std(y)==0:raise ValueError('小提琴图至少需要两个不同的样本值。')
            artists=ax.violinplot([y],positions=[x],widths=.8,showmeans=False,showmedians=True)
            for body in artists['bodies']:body.set(facecolor=color,edgecolor=color,alpha=alpha,label=label)
        return 'Samples',layer['y']
    if kind in ('bar','barh','forest'):
        key=layer['y'] if kind=='forest' else layer['x']
        raw=f[key].to_numpy(dtype=object)
        if kind=='forest':numeric=False
        else:
            numeric=all(isinstance(v,(int,float,np.number)) for v in raw)
            if numeric:coords=np.asarray(raw,dtype=float)
        if categories is not None:
            numeric=False;coords=np.array([categories[str(v)] for v in raw],dtype=float)
        elif not numeric:coords=np.arange(len(raw),dtype=float)
        good=np.isfinite(y)&np.isfinite(coords)
        if not good.any():raise ValueError('没有可绘制的数值。')
        coords=coords[good];y=y[good];raw=raw[good]
        value_log=panel['xlog'] if kind in ('barh','forest') else panel['ylog']
        category_log=panel['ylog'] if kind in ('barh','forest') else panel['xlog']
        if value_log and np.any(y<=0):raise ValueError('对数轴的值必须大于0。')
        if category_log and (not numeric or np.any(coords<=0)):raise ValueError('分类轴不能使用对数，数值轴对数值须大于0。')
        error_key=layer.get('xerr' if kind in ('barh','forest') else 'yerr','')
        errors=None
        if error_key:
            errors=_values(f,error_key)[good]
            if not np.isfinite(errors).all() or np.any(errors<0):raise ValueError('误差列须为有限非负数。')
        if kind=='forest':
            if errors is None:raise ValueError('森林图请选择X误差列，区间表示输入值±误差。')
            if value_log and np.any(y-errors<=0):raise ValueError('误差区间超出正值对数域。')
            ax.errorbar(y,coords,xerr=errors,fmt=layer['marker'] or 'o',color=color,capsize=3,label=label,lw=lw)
            ax.set_yticks(coords,[str(v) for v in raw]);return layer['x'],layer['y']
        spacing=np.diff(np.unique(coords));spacing=spacing[spacing>0]
        width=float(layer.get('width',.8))*(spacing.min() if len(spacing) else 1)/group_count
        if not 0<float(layer.get('width',.8))<=1:raise ValueError('柱宽比例须大于0且不超过1。')
        shifted=coords+(group_index-(group_count-1)/2)*width
        if errors is not None and value_log and np.any(y-errors<=0):raise ValueError('误差区间超出正值对数域。')
        if kind=='bar':ax.bar(shifted,y,width=width,color=color,alpha=alpha,label=label,yerr=errors,capsize=3)
        else:ax.barh(shifted,y,height=width,color=color,alpha=alpha,label=label,xerr=errors,capsize=3)
        if not numeric:
            ticks=list(categories.values()) if categories is not None else coords
            names=list(categories) if categories is not None else [str(v) for v in raw]
            if kind=='bar':ax.set_xticks(ticks,names,rotation=90 if len(names)>15 else (45 if len(names)>8 else 0))
            else:ax.set_yticks(ticks,names)
        return (layer['x'],layer['y']) if kind=='bar' else (layer['y'],layer['x'])
    x=_values(f,layer['x']);valid=np.isfinite(x)&np.isfinite(y)
    if not valid.any():raise ValueError('没有有限数值点。')
    if (panel['xlog'] and np.any(x[valid]<=0)) or (panel['ylog'] and np.any(y[valid]<=0)):raise ValueError('对数坐标数据必须大于0。')
    if kind in ('step','area'):
        xx=x.copy();yy=y.copy();xx[~valid]=np.nan;yy[~valid]=np.nan
        if kind=='step':ax.step(xx,yy,where='mid',color=color,lw=lw,label=label)
        else:
            if panel['ylog']:raise ValueError('面积图的零基线不支持对数Y轴。')
            ax.fill_between(xx,0,yy,color=color,alpha=alpha,label=label)
        return layer['x'],layer['y']
    if kind in ('errorbar','band'):
        errors={}
        for name in ('xerr','yerr'):
            if layer.get(name):
                values=_values(f,layer[name])
                if np.any(values[np.isfinite(values)]<0):raise ValueError('误差列不能包含负数。')
                valid&=np.isfinite(values);errors[name]=values
        if not errors or (kind=='band' and 'yerr' not in errors):raise ValueError('请选择误差列；误差带需要Y误差列，不会自动生成置信区间。')
        if not valid.any():raise ValueError('没有同时有效的坐标与误差。')
        x,y=x[valid],y[valid];errors={k:v[valid] for k,v in errors.items()}
        for name,values in errors.items():
            if panel['xlog' if name=='xerr' else 'ylog'] and np.any((x if name=='xerr' else y)-values<=0):raise ValueError('误差区间超出对数轴正值范围。')
        if kind=='band':
            order=np.argsort(x,kind='stable');x,y,e=x[order],y[order],errors['yerr'][order]
            ax.plot(x,y,color=color,lw=lw,label=label)
            ax.fill_between(x,y-e,y+e,color=color,alpha=min(alpha,.3))
        else:ax.errorbar(x,y,**errors,fmt=layer['marker'] or 'o',linestyle=layer['linestyle'],color=color,lw=lw,capsize=3,label=label,markersize=ms)
    elif kind=='bubble':
        if not layer.get('size'):raise ValueError('气泡图请选择大小列。')
        sizes=_values(f,layer['size']);valid&=np.isfinite(sizes)
        if np.any(sizes[valid]<0) or not valid.any() or sizes[valid].max()<=0:raise ValueError('气泡大小列须非负且至少有一个正值。')
        ax.scatter(x[valid],y[valid],s=sizes[valid]/sizes[valid].max()*ms**2*10,color=color,alpha=alpha,label=label,edgecolors='white',linewidths=.5)
    elif kind=='hexbin':
        art=ax.hexbin(x[valid],y[valid],gridsize=bins,mincnt=1,cmap=layer_cmap(layer,project),xscale='log' if panel['xlog'] else 'linear',yscale='log' if panel['ylog'] else 'linear')
        fig.colorbar(art,ax=ax,pad=.025).set_label('Count')
    else:raise ValueError('未知图形类型。')
    return layer['x'],layer['y']



STACKS = ('stack_bar', 'stack_percent', 'stack_area')


@lru_cache(maxsize=256)
def _t_critical(df):
    """Two-sided 95% Student t critical value via quadrature of the density."""
    nodes, weights = np.polynomial.legendre.leggauss(32)
    norm = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    low, high = 0., 13.
    for _ in range(42):
        mid = (low + high) / 2
        x = (nodes + 1) * mid / 2
        density = norm * np.exp(-0.5 * (df + 1) * np.log1p(x * x / df))
        if mid / 2 * np.dot(weights, density) < 0.475:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def _category_label(value):
    # CSV reproduction loads numeric columns as floats, including integer groups.
    if isinstance(value, (float, np.floating)) and np.isfinite(value) and value.is_integer():
        return str(int(value))
    return str(value)


def _stack(ax, layers, frame, panel):
    kind, xkey = layers[0]['kind'], layers[0]['x']
    if panel['ylog'] or panel['xlog']:
        raise ValueError('堆叠图使用线性坐标轴。')
    if any((item['kind'], item['dataset'], item['x']) !=
           (kind, layers[0]['dataset'], xkey) for item in layers):
        raise ValueError('同一堆叠子图的图层需使用同一图型、文件和 X 列。')
    values = np.asarray([_values(frame, item['y']) for item in layers])
    if not values.size or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('组成值须为有限非负数，请补齐缺失值。')
    if kind == 'stack_area':
        x = _values(frame, xkey)
        if len(x) < 2 or not np.isfinite(x).all() or len(np.unique(x)) != len(x):
            raise ValueError('堆叠面积图至少需要两个不同的数值 X，同一 X 只保留一行。')
        order = np.argsort(x)
        x, values = x[order], values[:, order]
    else:
        labels = [_category_label(v) for v in frame[xkey].to_numpy(dtype=object)]
        if len(set(labels)) != len(labels):
            raise ValueError('堆叠柱每个类别对应一行，请先汇总重复类别。')
        x = np.arange(len(labels))
        ax.set_xticks(x, labels, rotation=45 if len(labels) > 8 else 0)
    if kind == 'stack_percent':
        totals = values.sum(axis=0)
        if (totals == 0).any():
            raise ValueError('百分比堆叠柱的每行总量必须大于零。')
        values = 100 * values / totals
        ax.set_ylim(0, 100)
    base = np.zeros(len(x))
    for item, series in zip(layers, values):
        style = dict(color=item['color'], alpha=item.get('alpha', .8), label=item['label'])
        if kind == 'stack_area':
            ax.fill_between(x, base, base + series, **style)
        else:
            ax.bar(x, series, bottom=base, width=item.get('width', .8), **style)
        base += series
    return xkey, 'Share (%)' if kind == 'stack_percent' else 'Value'


def _comparison(ax, layer, frame, panel):
    kind, xkey, ykey = layer['kind'], layer['x'], layer['y']
    if panel['xlog']:
        raise ValueError('分组坐标轴使用线性刻度。')
    y = _values(frame, ykey)
    color, label = layer['color'], layer['label']
    alpha, size = float(layer.get('alpha', .8)), float(layer['markersize'])
    if kind == 'paired':
        x = _values(frame, xkey)
        valid = np.isfinite(x) & np.isfinite(y)
        pairs = np.vstack([x[valid], y[valid]])
        if not valid.any() or (panel['ylog'] and (pairs <= 0).any()):
            raise ValueError('请选择同一行配对的有效观测；对数 Y 须为正值。')
        lines = ax.plot([xkey, ykey], pairs, marker='o', color=color,
                        alpha=alpha, markersize=size, linewidth=layer['linewidth'])
        lines[0].set_label(label)
        return '', 'Value'
    raw = frame[xkey].to_numpy(dtype=object)
    groups = {}
    for category, value in zip(raw, y):
        if np.isfinite(value) and category is not None and str(category).strip() and category == category:
            groups.setdefault(_category_label(category), []).append(value)
    if not groups:
        raise ValueError('没有有效的分组观测。')
    rng = np.random.default_rng(814)
    for index, (name, sample) in enumerate(groups.items()):
        sample = np.asarray(sample)
        if panel['ylog'] and (sample <= 0).any():
            raise ValueError('对数 Y 轴要求样本为正值。')
        ax.xaxis.update_units([name])
        pos = float(np.asarray(ax.convert_xunits(name)).ravel()[0])
        style = dict(color=color, alpha=alpha, label=label if index == 0 else None)
        if kind == 'strip':
            ax.scatter(pos + rng.uniform(-.18, .18, len(sample)), sample, s=size**2, **style)
        else:
            if len(sample) < 2:
                raise ValueError('计算 95% 置信区间时，每组至少需要两个有效样本。')
            mean = np.mean(sample)
            margin = _t_critical(len(sample) - 1) * np.std(sample, ddof=1) / math.sqrt(len(sample))
            if panel['ylog'] and mean <= margin:
                raise ValueError('置信区间超出对数 Y 轴的正值范围。')
            ax.errorbar(pos, mean, yerr=margin, fmt='o', capsize=4, markersize=size,
                        linewidth=layer['linewidth'], **style)
    return xkey, ykey


def _sample_profile(ax, layer, dataset, panel, index, count):
    """Draw one horizontal group on a shared measurement axis."""
    if panel['xlog'] or panel['ylog']:
        raise ValueError('雨云图和山脊图使用线性坐标轴。')
    sample = _values(dataset.frame, layer['y'])
    sample = sample[np.isfinite(sample)]
    if len(sample) < 2 or np.ptp(sample) == 0:
        raise ValueError('每组至少需要两个不同的有限观测值。')
    bandwidth = 1.06 * np.std(sample, ddof=1) * len(sample) ** (-0.2)
    grid = np.linspace(sample.min() - 2 * bandwidth, sample.max() + 2 * bandwidth, 320)
    density = np.zeros_like(grid)
    for start in range(0, len(sample), 2048):
        offsets = (grid[:, None] - sample[start:start + 2048]) / bandwidth
        density += np.exp(-0.5 * offsets ** 2).sum(axis=1)
    rain = layer['kind'] == 'raincloud'
    base = count - index
    height = density / density.max() * (0.48 if rain else 1.25)
    color = layer['color']
    alpha = float(layer.get('alpha', 0.8))
    z = 2 + 4 * index
    ax.fill_between(grid, base, base + height, facecolor=color, alpha=alpha,
                    edgecolor='none', zorder=z)
    ax.plot(grid, base + height, color=color, linewidth=layer['linewidth'], zorder=z + 1)
    ax.plot([grid[0], grid[-1]], [base, base], color=color, linewidth=0.65, zorder=z + 1)
    if rain:
        rng = np.random.default_rng(814)
        jitter = rng.uniform(0.15, 0.38, len(sample))
        ax.scatter(sample, base - jitter, s=float(layer['markersize']) ** 2 * 0.45,
                   color=color, alpha=min(alpha, 0.65), edgecolors='none', zorder=z + 1)
        q1, median, q3 = np.percentile(sample, [25, 50, 75])
        ax.plot([q1, q3], [base - 0.07] * 2, linewidth=3.5, color=color,
                solid_capstyle='round', zorder=z + 2)
        ax.plot(median, base - 0.07, marker='o', markersize=4, color='white',
                markeredgecolor=color, zorder=z + 3)
    return 'Value', ''

def render_project(project,datasets,figure=None):
    palette_colors(project)
    rows,cols=_validate_layout(project)
    width,height=float(project['width_mm']),float(project['height_mm'])
    fs=float(project['fontsize']); dpi=int(project['dpi'])
    if not (30<=width<=1000 and 30<=height<=1000 and 4<=fs<=72 and 72<=dpi<=1200):
        raise ValueError('尺寸30–1000 mm，字号4–72 pt，分辨率72–1200 dpi。')
    with rc_context():
        fig=figure if figure is not None else Figure()
        fig.clear()
        fig.set_size_inches(width/25.4,height/25.4,forward=False)
        fig.set_dpi(min(dpi,150))  # export dpi is passed explicitly to savefig
        fig.set_layout_engine('constrained')
        gs=fig.add_gridspec(rows,cols)
        first=None
        base_project=project
        for i,p in enumerate(base_project['panels']):
            # 每幅图在独立的绘图配置中创建，防止相邻子图继承线型、字体和刻度。
            project={**base_project,**p.get('appearance',{})}
            fs=float(project['fontsize'])
            if not 4<=fs<=72:raise ValueError('子图字号必须为 4–72 pt。')
            palette_colors(project)
            with rc_context(style_rc(project)):
                r,c,rs,cs=[int(p[k]) for k in ('row','col','rowspan','colspan')]
                slot=gs[r:r+rs,c:c+cs]
                upper=right=None
                if p.get('gap'):
                    if p['ylog'] or any(t['sharey'] for t in project['panels']) or any(l.get('right') or l['kind'] not in ('line','scatter') for l in p['layers']):
                        raise ValueError('断轴仅支持独立线性 Y 轴上的折线和散点，请关闭共享 Y 和右轴。')
                    split=slot.subgridspec(2,1,hspace=.04)
                    slot=split[1]
                    upper=fig.add_subplot(split[0])
                    upper._panel=i
                ax=fig.add_subplot(slot,sharex=first if p.get('sharex') else None,sharey=first if p.get('sharey') else None)
                ax._panel=i
                if upper is not None:upper.sharex(ax)
                if first is None: first=ax
                xname,yname='',''
                distributions=[item for item in p['layers'] if item['kind'] in ('box','violin')]
                profiles = [item for item in p['layers'] if item['kind'] in ('raincloud', 'ridgeline')]
                if any(item['kind'] in STACKS for item in p['layers']) and len({item['kind'] for item in p['layers']}) != 1:
                    raise ValueError('堆叠图请放在独立子图中。')
                if profiles and len({item['kind'] for item in p['layers']}) > 1:
                    raise ValueError('请将不同图型放在不同子图中，以保留各组的独立位置。')
                stacked = any(item['kind'] in STACKS for item in p['layers'])
                for layer_index, layer in enumerate(p['layers']):
                    if layer['dataset'] not in datasets:
                        raise ValueError('图层引用的数据源不存在，请重新选择。')
                    dataset=datasets[layer['dataset']]
                    if layer['kind'] in ('matrix_heatmap','matrix_contour'):
                        xname,yname=_matrix(ax,layer,dataset,dict(p,_project=project),fig)
                    elif stacked:
                        if layer_index == 0:
                            xname, yname = _stack(ax, p['layers'], dataset.frame, p)
                    elif layer['kind'] in ('paired', 'strip', 'mean_ci'):
                        xname, yname = _comparison(ax, layer, dataset.frame, p)
                    elif profiles:
                        xname,yname = _sample_profile(ax, layer, dataset, p, layer_index, len(profiles))
                    elif layer['kind'] in ('line','scatter'):
                        if layer.get('right'):
                            if right is None:
                                right=ax.twinx()
                                right._panel=i
                                right.set_ylabel(p.get('right_label') or layer['y'])
                                if p.get('right_lim'):right.set_ylim(*p['right_lim'])
                            xname,_=_curve(right,layer,dataset,dict(p,ylog=False))
                        else:
                            xname,yname=_curve(ax,layer,dataset,p)
                            if upper is not None:_curve(upper,layer,dataset,p)
                    else:
                        group=[item for item in p['layers'] if item['kind']==layer['kind']]
                        categories=None
                        if layer['kind'] in ('bar','barh'):
                            groups=[datasets[item['dataset']].frame[item['x']].to_numpy(dtype=object) for item in group]
                            if any(not isinstance(v,(int,float,np.number)) for values in groups for v in values):
                                categories={name:j for j,name in enumerate(dict.fromkeys(str(v) for values in groups for v in values))}
                        position=next((j for j,item in enumerate(distributions) if item is layer),0)
                        group_index=next(j for j,item in enumerate(group) if item is layer)
                        xname,yname=_extra_plot(ax,layer,dataset,p,fig,project,position,group_index,len(group),categories)
                if profiles:
                    ax.set_yticks(range(len(profiles), 0, -1), [item['label'] or item['y'] for item in profiles])
                if distributions:ax.set_xticks(range(1,len(distributions)+1),[item['label'] for item in distributions])
                if p['letter']:
                    ax.set_title(f'({string.ascii_lowercase[i]})  {p["title"]}',loc='left',fontweight='bold')
                else:
                    ax.set_title(p['title'])
                ax.set_xlabel(p['xlabel'] or xname)
                ax.set_ylabel(p['ylabel'] or yname)
                if p['xlog']: ax.set_xscale('log')
                if p['ylog']: ax.set_yscale('log')
                for name in ('x','y'):
                    limits=_bounds(p[name+'lim'],name.upper()+'轴范围')
                    if limits:
                        if p[name+'log'] and limits[0]<=0:
                            raise ValueError('对数轴范围须大于0。')
                        getattr(ax,'set_'+name+'lim')(*limits)
                if p['grid']:
                    ax.grid(True,alpha=.2)
                else:
                    ax.grid(False)
                if project.get('style', 'classic') == 'classic':
                    ax.tick_params(direction='in',top=True,right=True)
                host=ax
                if upper is not None:
                    low,high=ax.get_ylim();a,b=p['gap']
                    if not low<a<b<high:raise ValueError('省略区间必须位于当前 Y 范围之内。')
                    upper.set_ylim(b,high);ax.set_ylim(low,a)
                    upper.spines.bottom.set_visible(False);ax.spines.top.set_visible(False)
                    upper.tick_params(bottom=False,labelbottom=False);ax.tick_params(top=False)
                    upper.grid(p['grid'])
                    for loc in ('left','center'):
                        upper.set_title(ax.get_title(loc=loc),loc=loc);ax.set_title('',loc=loc)
                    for part,h in [(upper,0),(ax,1)]:
                        part.plot([0,1],[h,h],transform=part.transAxes,marker=[(-1,-.6),(1,.6)],ms=9,ls='none',color='k',clip_on=False)
                    host=upper
                if p.get('zoom') and (right is not None or upper is not None or any(l['kind'] not in ('line','scatter') for l in p['layers'])):
                    raise ValueError('局部放大请使用普通单 Y 轴折线或散点。')
                if p.get('marks') and upper is not None:raise ValueError('断轴与标注请分开使用。')
                _decorate(ax,p)
                handles,labels=ax.get_legend_handles_labels()
                if right is not None:
                    h,t=right.get_legend_handles_labels();handles+=h;labels+=t
                    host=right
                if p['legend'] and handles:
                    host.legend(handles,labels,frameon=False,fontsize=style_rc(project).get('legend.fontsize',max(5,fs-2)),loc=tuple(p['legend_xy']) if p.get('legend_xy') else 'best')
        return fig

# V9 所有绘制和拟合都随独立脚本导出，保持仅依赖 NumPy 和 Matplotlib。
def _nonlinear(x,y,kind):
    if len(np.unique(x)) < 5 or np.ptp(y)==0:
        raise ValueError('非线性拟合至少需要 5 个不同 X 和变化的 Y。')
    if kind=='power' and np.min(x)<=0:
        raise ValueError('幂函数拟合要求 X 全为正。')
    z=np.log(x) if kind=='power' else x
    base,span=z.min(),np.ptp(z)
    u=(z-base)/span
    def basis(t,q):
        if kind in ('power','exp'):
            return np.exp(q[0]*(t-.5))
        r=(t-q[0])/np.exp(q[1])
        return np.exp(-.5*r*r) if kind=='gauss' else 1/(1+np.exp(np.clip(-r,-700,700)))
    # 固定形状参数后解析消去线性系数，逐步缩小形状参数搜索区间。
    def loss(q):
        b=basis(u,q)
        d=b-b.mean()
        den=np.sum(d*d)
        if den < 1e-25:return np.inf,0.,0.
        a=np.sum(d*(y-y.mean()))/den
        c=y.mean()-a*b.mean()
        return np.mean((y-c-a*b)**2),a,c
    if kind in ('power','exp'):
        seeds=[[k] for k in [-20,-8,-4,-2,-1,-.25,.25,1,2,4,8,20]]
        step=np.array([3.]);lo=[-80];hi=[80]
    else:
        seeds=[[i,j] for i in [*np.linspace(0,1,7),u[y.argmax()],u[y.argmin()]] for j in (-5,-3,-2,-1,0)]
        step=np.array([.15,.6]);lo=[-1,-10];hi=[2,3]
    q=np.array(min(seeds,key=lambda v:loss(v)[0]),dtype=float)
    for _ in range(100):
        moves=[q]+[np.clip(q+s*d,lo,hi) for d in np.diag(step) for s in (1,-1)]
        best=min(moves,key=lambda v:loss(v)[0])
        if np.array_equal(best,q):step*=.5
        q=best
        if max(step)<1e-7:break
    err,a,c=loss(q)
    if not np.isfinite(err) or err>=np.var(y)*.999999:
        raise ValueError('拟合不稳定，请检查模型或数据范围。')
    xx=np.linspace(x.min(),x.max(),500)
    yy=c+a*basis(((np.log(xx) if kind=='power' else xx)-base)/span,q)
    return xx,yy,1-err/np.var(y)

def _processed(x,y,layer):
    win=int(layer.get('smooth',1));stride=int(layer.get('stride',1))
    if win<1 or win%2==0 or stride<1 or (win>1 and win>len(x)):
        raise ValueError('平滑窗口需为不超过行数的正奇数，抽稀步长至少为 1。')
    valid=np.isfinite(x)&np.isfinite(y)
    if win>1:
        # 各连续区段独立滑动均值，不跨越缺测点。
        y=y.copy()
        edges=np.flatnonzero(np.diff(np.r_[False,valid,False]))
        for a,b in edges.reshape(-1,2):
            s=np.r_[0,np.cumsum(y[a:b],dtype=float)]
            i=np.arange(b-a)
            l=np.maximum(i-win//2,0);r=np.minimum(i+win//2+1,b-a)
            y[a:b]=(s[r]-s[l])/(r-l)
    idx=np.arange(0,len(x),stride)
    if stride>1:
        idx=np.unique(np.r_[idx,len(x)-1,np.flatnonzero(~valid & np.r_[True,valid[:-1]])])
    return x[idx],y[idx],idx

def _decorate(ax,p):
    for m in p.get('marks',[]):
        k=m['kind'];v=m['v'];t=m.get('text','')
        if k=='text':
            ax.annotate(t,v,xytext=(12,15),textcoords='offset points',arrowprops=dict(arrowstyle='->',lw=.8))
        elif k=='sig':
            a,b,h=v
            ax.plot([a,b],[h,h],color='.2',marker='|',clip_on=False)
            ax.annotate(t,((a+b)/2,h),xytext=(0,3),textcoords='offset points',ha='center')
        elif k in ('x','y'):
            (ax.axvline if k=='x' else ax.axhline)(v[0],ls='--',lw=1,color='.35')
        elif k in ('xs','ys'):
            (ax.axvspan if k=='xs' else ax.axhspan)(*v,color='#748fa9',alpha=.19)
    if p.get('zoom'):
        x1,x2,y1,y2=p['zoom']
        if not ax.lines and not ax.collections:raise ValueError('请先添加曲线或散点。')
        sub=ax.inset_axes([.57,.55,.39,.39],zorder=6)
        for line in ax.lines:
            if hasattr(line,'_source') or line.get_label().find(' fit:')>=0:
                sub.plot(*line.get_data(),color=line.get_color(),ls=line.get_linestyle(),marker=line.get_marker(),lw=line.get_linewidth(),ms=3)
        for col in ax.collections:
            if hasattr(col,'_source'):
                sub.scatter(*col.get_offsets().T,s=8,color=col.get_facecolor())
        sub.set(xscale=ax.get_xscale(),yscale=ax.get_yscale(),xlim=(x1,x2),ylim=(y1,y2))
        sub.tick_params(labelsize=6)
        ax.indicate_inset_zoom(sub,edgecolor='.3')

