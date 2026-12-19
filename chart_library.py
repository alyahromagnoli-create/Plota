"""Offline chart selector with thumbnails rendered by Plota."""
import tkinter as tk
from tkinter import ttk

CATEGORIES = {
    '特色分布': ('雨云图', '山脊图', '小提琴图', '箱线图'),
    '实验对比': ('配对点图', '分组散点图', '均值与置信区间', '误差棒', '误差带', '森林图'),
    '趋势与关系': ('折线', '散点', '阶梯图', '面积图', '气泡图', '六边形密度'),
    '类别与组成': ('柱状图', '横向柱状图', '堆叠柱状图', '百分比堆叠柱状图', '堆叠面积图'),
    '频率与分布': ('直方图', '核密度', '累计分布'),
    '矩阵': ('相关矩阵', '矩阵热力图', '矩阵等高线'),
}


class ChartLibrary(tk.Toplevel):
    def __init__(self, parent, images, selected, choose):
        super().__init__(parent)
        self.title('图型库')
        self.transient(parent)
        self.configure(background='white')
        self.resizable(False, False)
        self.selected = selected
        self.choose = choose
        self.images = images
        self.bind('<Escape>', lambda event: self.destroy())
        body = ttk.Frame(self, padding=(20, 16))
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='图型库', font=('Microsoft YaHei UI', 16, 'bold')).grid(
            row=0, column=0, columnspan=2, sticky='w', pady=(0, 14))
        rail = ttk.Frame(body)
        rail.grid(row=1, column=0, sticky='nsw', padx=(0, 16))
        self.cards = ttk.Frame(body)
        self.cards.grid(row=1, column=1, sticky='nw')
        self.filters = {}
        for category in CATEGORIES:
            button = ttk.Button(rail, text=category, width=10, command=lambda c=category: self.show(c))
            button.pack(fill='x', pady=(0, 5))
            self.filters[category] = button
        self.show(next(name for name, charts in CATEGORIES.items() if selected in charts))
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        px = max(0, min(parent.winfo_rootx()+28, self.winfo_screenwidth()-w-15))
        py = max(0, min(parent.winfo_rooty()+55, self.winfo_screenheight()-h-75))
        self.geometry(f'+{px}+{py}')
        self.buttons[selected].focus_set()

    def show(self, category):
        for name, button in self.filters.items():
            button.configure(style='Selected.TButton' if name == category else 'Quiet.TButton')
        for child in self.cards.winfo_children():
            child.destroy()
        self.buttons = {}
        for i, name in enumerate(CATEGORIES[category]):
            caption = ('✓  ' + name) if self.selected == name else name
            button = ttk.Button(self.cards, image=self.images[name], text=caption, compound='top',
                                style='ChartSelected.TButton' if self.selected == name else 'Chart.TButton',
                                command=lambda value=name: self.select(value))
            button.grid(row=i//3, column=i%3, sticky='nsew', padx=(0, 7), pady=(0, 7))
            self.buttons[name] = button

    def select(self, name):
        self.choose(name)
        self.destroy()

