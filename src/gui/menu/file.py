import os
import tkinter as tk
from src.common import config, utils
from src.gui.interfaces import MenuBarItem
from tkinter.filedialog import askopenfilename, asksaveasfilename
from tkinter.messagebox import askyesno


class File(MenuBarItem):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, '檔案', **kwargs)
        # parent.add_cascade(label='檔案', menu=self)

        self.add_command(
            label='新增流程',
            command=utils.async_callback(self, File._new_routine),
            state=tk.DISABLED
        )
        self.add_command(
            label='儲存流程',
            command=utils.async_callback(self, File._save_routine),
            state=tk.DISABLED
        )
        self.add_separator()
        self.add_command(label='讀取指令書', command=utils.async_callback(self, File._load_commands))
        self.add_command(
            label='讀取流程',
            command=utils.async_callback(self, File._load_routine),
            state=tk.DISABLED
        )

    def enable_routine_state(self):
        self.entryconfig('新增流程', state=tk.NORMAL)
        self.entryconfig('儲存流程', state=tk.NORMAL)
        self.entryconfig('讀取流程', state=tk.NORMAL)

    @staticmethod
    @utils.run_if_disabled('\n[!] Auto Maple啟用時無法建立新流程')
    def _new_routine():
        if config.routine.dirty:
            if not askyesno(title='新增流程',
                            message='目前的流程有未儲存的變更。 '
                                    '確定要繼續嗎？',
                            icon='warning'):
                return
        config.routine.clear()

    @staticmethod
    @utils.run_if_disabled('\n[!] Auto Maple啟用時無法儲存流程')
    def _save_routine():
        file_path = asksaveasfilename(initialdir=get_routines_dir(),
                                      title='儲存流程',
                                      filetypes=[('*.csv', '*.csv')],
                                      defaultextension='*.csv')
        if file_path:
            config.routine.save(file_path)

    @staticmethod
    @utils.run_if_disabled('\n[!] Auto Maple啟用時無法讀取流程')
    def _load_routine():
        if config.routine.dirty:
            if not askyesno(title='讀取流程',
                            message='目前的流程有未儲存的變更。 '
                                    '確定要繼續嗎？',
                            icon='warning'):
                return
        file_path = askopenfilename(initialdir=get_routines_dir(),
                                    title='選擇一個流程',
                                    filetypes=[('*.csv', '*.csv')])
        if file_path:
            config.routine.load(file_path)

    @staticmethod
    @utils.run_if_disabled('\n[!] Auto Maple啟用時無法讀取指令書')
    def _load_commands():
        if config.routine.dirty:
            if not askyesno(title='讀取指令書',
                            message='讀取新的指令書將會捨棄目前未儲存的流程。'
                                    '確定要繼續嗎？',
                            icon='warning'):
                return
        file_path = askopenfilename(initialdir=os.path.join(config.RESOURCES_DIR, 'command_books'),
                                    title='選擇一個指令書',
                                    filetypes=[('*.py', '*.py')])
        if file_path:
            config.bot.load_commands(file_path)



def get_routines_dir():
    target = os.path.join(config.RESOURCES_DIR, 'routines', config.bot.command_book.name)
    if not os.path.exists(target):
        os.makedirs(target)
    return target
