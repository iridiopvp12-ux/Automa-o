import FreeSimpleGUI as sg
import os
import subprocess
from pathlib import Path
from typing import List

from app.config import ConfigLoader
from app.ui.admin_window import AdminWindow 

class AdminMenuWindow:
    """Janela que serve como hub para as funções administrativas."""

    def __init__(self, config: ConfigLoader, username: str):
        self.config = config; self.username = username
        self.window: sg.Window | None = None
        self.font_family = self.config.font_family

    def _get_log_folder_path(self) -> Path:
        """Retorna o caminho para a pasta de logs."""
        return self.config.base_path / 'Logs_Analisador'

    def _open_log_folder(self) -> None:
        """Abre a pasta de logs no explorador de arquivos."""
        log_folder = self._get_log_folder_path()
        if not log_folder.exists():
            sg.popup_ok(f"A pasta de logs ainda não existe.\nCaminho esperado: {log_folder}", title="Aviso")
            return
        
        try:
            os.startfile(str(log_folder.resolve())) # Para Windows
        except AttributeError:
            try:
                subprocess.run(['xdg-open', str(log_folder.resolve())]) # Para Linux
            except FileNotFoundError:
                try:
                    subprocess.run(['open', str(log_folder.resolve())]) # Para macOS
                except FileNotFoundError:
                     sg.popup_error(f"Não foi possível abrir a pasta de logs automaticamente.\n"
                                    f"Por favor, navegue manualmente para:\n{log_folder.resolve()}", title="Erro")

    def _build_layout(self) -> List[List[sg.Element]]:
        """Cria o layout do painel admin."""
        btn_exit = self.config.btn_colors.get('exit', {})
        btn_admin_action = self.config.btn_colors.get('admin', {}) 
        BG_COLOR = self.config.theme_definition.get('BACKGROUND', '#0F172A')
        TEXT_COLOR = self.config.theme_definition.get('TEXT', '#FAFAFA')

        layout = [
            [sg.Text('Painel Administrativo', font=(self.font_family, 20, 'bold'), justification='center', 
                     expand_x=True, pad=((0,0),(15,10)), background_color=BG_COLOR, text_color=TEXT_COLOR)],
            [sg.HorizontalSeparator()],
            [sg.VPush()],
            [sg.Button('Gerenciar Usuários', key='-MANAGE_USERS-', font=(self.font_family, 12), size=(25, 2),
                       button_color=btn_admin_action.get('normal', '#3A8DCD'),
                       mouseover_colors=btn_admin_action.get('hover', '#0a2e57'),
                       tooltip='Adicionar novos usuários ao sistema')],
            [sg.Button('Abrir Pasta de Logs', key='-OPEN_LOGS-', font=(self.font_family, 12), size=(25, 2),
                       button_color=btn_admin_action.get('normal', '#3A8DCD'),
                       mouseover_colors=btn_admin_action.get('hover', '#0a2e57'),
                       tooltip='Abrir a pasta onde os logs de execução são salvos')],
            [sg.VPush()],
            [sg.HorizontalSeparator()],
            [sg.Push(), 
             sg.Button('Voltar', key='-BACK-', font=(self.font_family, 11), size=(15, 1),
                       button_color=btn_exit.get('normal', '#4B5563'),
                       mouseover_colors=btn_exit.get('hover', '#6B7280'),
                       tooltip='Voltar para o menu principal')]
        ]
        return layout

    def run(self) -> None:
        """Exibe o painel admin."""
        layout = self._build_layout()
        self.window = sg.Window('Massucatti - Painel Admin', layout, size=(450, 400), 
                                finalize=True, modal=True, element_justification='center',
                                icon=self.config.app_icon_path)
        while True:
            event, values = self.window.read()
            if event == sg.WIN_CLOSED or event == '-BACK-': break
            if event == '-MANAGE_USERS-':
                user_admin_win = AdminWindow(self.config); user_admin_win.run() 
            if event == '-OPEN_LOGS-': self._open_log_folder()
        self.window.close()
