import FreeSimpleGUI as sg
import threading
import subprocess
import os
import sys 
import logging
from pathlib import Path
from typing import List, Optional, Tuple

from app.config import ConfigLoader
from app.ui.admin_window import AdminWindow
# --- CORREÇÃO AQUI ---
# O nome da classe em auth.py é 'AuthManager', não 'Authenticator'.
from app.auth import AuthManager

from app.fiscal_logic import (
    setup_logging,
    executar_analise_completa
)


class AnalyzerWindow:
    """Encapsula a criação e o loop de eventos da janela do Analisador Fiscal."""

    def __init__(self, config: ConfigLoader, username: str, permissions: List[str]):
        self.config = config
        self.username = username
        self.permissions = permissions 
        self.window: sg.Window | None = None
        self.report_path: Optional[Path] = None

    def _build_layout(self) -> List[List[sg.Element]]:
        """Cria o layout da janela do analisador."""
        font_family = self.config.font_family
        btn_main = self.config.btn_colors.get('main', {})
        btn_admin = self.config.btn_colors.get('admin', {})
        btn_exit = self.config.btn_colors.get('exit', {})
        INPUT_BG_COLOR = self.config.theme_definition.get('INPUT', '#1E293B')
        TEXT_COLOR = self.config.theme_definition.get('TEXT', '#FAFAFA')
        BG_COLOR = self.config.theme_definition.get('BACKGROUND', '#0F172A')

        input_section = [
             [sg.Text('Arquivo SPED Fiscal:', size=(22, 1), justification='right', font=(font_family, 10), background_color=INPUT_BG_COLOR, text_color=TEXT_COLOR), sg.Input(key='-SPED_FILE-', readonly=True, enable_events=True), sg.FileBrowse('Procurar SPED', file_types=(("Arquivos de Texto", "*.txt"),), font=(font_family, 10), tooltip='Selecione o arquivo SPED .txt a ser analisado')],
             [sg.Text('Pasta com os XMLs:', size=(22, 1), justification='right', font=(font_family, 10), background_color=INPUT_BG_COLOR, text_color=TEXT_COLOR), sg.Input(key='-XML_FOLDER-', readonly=True, enable_events=True), sg.FolderBrowse('📁 Procurar', font=(font_family, 10), tooltip='Selecione a pasta contendo os arquivos XML das notas fiscais')],
             [sg.Text('Regras de Acumuladores:', size=(22, 1), justification='right', font=(font_family, 10), background_color=INPUT_BG_COLOR, text_color=TEXT_COLOR), sg.Input(key='-REGRAS_FILE-', readonly=True, enable_events=True), sg.FileBrowse('📁 Procurar', file_types=(("CSV/Excel", "*.csv;*.xlsx"),), font=(font_family, 10), tooltip='Selecione o arquivo .csv ou .xlsx com as regras de CNPJ/CFOP x Acumulador')],
             [sg.HorizontalSeparator(pad=((0,0),(5,5)))],
             [sg.Text('Regras Detalhadas (Opcional):', size=(22, 1), justification='right', font=(font_family, 10, 'italic'), background_color=INPUT_BG_COLOR, text_color=TEXT_COLOR), sg.Button('Anexar Regras', key='-ADD_RULES_BTN-', font=(font_family, 10)), sg.Text('Nenhum arquivo anexado.', key='-RULES_STATUS_TEXT-', font=(font_family, 9, 'italic'), background_color=INPUT_BG_COLOR, text_color='#AAAAAA', size=(30,1)), sg.Input(key='-REGRAS_DETALHADAS_PATH-', visible=False, enable_events=False)]
        ]

        botoes_rodape = [
            sg.Button('✅ Abrir Relatório', key='-OPEN_REPORT-', font=(font_family, 11, 'bold'), button_color=btn_main.get('normal', '#007ACC'), mouseover_colors=btn_main.get('hover', '#0099FF'), disabled_button_color=('#FAFAFA', btn_main.get('disabled', '#4A4A4A')), visible=False, disabled=True, tooltip='Abrir a planilha Excel gerada com o resultado da análise'),
            sg.Push(background_color=BG_COLOR),
        ]

        if 'manage_users' in self.permissions:
            botoes_rodape.append(
                sg.Button('⚙️ Gerenciar Usuários', key='-ADMIN_PANEL-', font=(font_family, 11, 'bold'),
                          button_color=(btn_admin.get('text', '#FFFFFF'), btn_admin.get('normal', '#5A5A5A')), 
                          mouseover_colors=(btn_admin.get('text', '#FFFFFF'), btn_admin.get('hover', '#7A7A7A')), 
                          tooltip='Abrir painel para criar/excluir usuários')
            )

        botoes_rodape.append(
            sg.Button('❌ Voltar', key='-SAIR-', font=(font_family, 11, 'bold'), button_color=(btn_exit.get('text', '#FFFFFF'), btn_exit.get('normal', '#4B5563')), mouseover_colors=(btn_exit.get('text', '#FFFFFF'), btn_exit.get('hover', '#6B7280')), tooltip='Voltar para o menu principal')
        )

        layout = [
             [sg.Text('Analisador Fiscal Massucatti', font=(font_family, 22, 'bold'), justification='center', expand_x=True, pad=((0,0),(15,5)), background_color=BG_COLOR, text_color=TEXT_COLOR)],
             [sg.Text('Conciliação de SPED Fiscal vs. XMLs de Notas Fiscais', font=(font_family, 11), justification='center', expand_x=True, background_color=BG_COLOR, text_color=TEXT_COLOR)],
             [sg.HorizontalSeparator(pad=((0,0),(10,15)))],
             [sg.Column(input_section, background_color=INPUT_BG_COLOR, pad=(10,10), expand_x=True, element_justification='center')],
             [sg.VPush(background_color=BG_COLOR)],
             [sg.Button('▶ INICIAR ANÁLISE COMPLETA', key='-START-', font=(font_family, 14, 'bold'),
                       size=(35, 2), button_color=btn_main.get('normal', '#007ACC'),
                       mouseover_colors=btn_main.get('hover', '#0099FF'),
                       disabled_button_color=('#FAFAFA', btn_main.get('disabled', '#4A4A4A')),
                       disabled= not ('run_analysis' in self.permissions),
                       tooltip='Iniciar o processo de conciliação fiscal (Requer permissão)')],
             [sg.VPush(background_color=BG_COLOR)],
             [sg.Multiline(size=(90, 10), key='-OUTPUT-', background_color='#212121', text_color='#E0E0E0', disabled=True, autoscroll=True, reroute_stdout=True, reroute_stderr=True, font=(font_family, 9), expand_x=True)],
             [sg.ProgressBar(100, orientation='h', size=(60, 20), key='-PROGRESS_BAR-', expand_x=True)],
             [sg.Graph((20,20), (0,0), (20,20), key='-STATUS_DOT-', background_color=BG_COLOR), sg.Text('Status: Aguardando arquivos...', key='-STATUS_TEXT-', font=(font_family, 10), expand_x=True, background_color=BG_COLOR, text_color=TEXT_COLOR)],
             [sg.HorizontalSeparator(pad=((0,0),(15,5)))],
             botoes_rodape
        ]
        return layout

    def _open_report(self) -> None:
        """Abre o arquivo de relatório gerado."""
        if self.report_path and self.report_path.exists():
            try:
                if os.name == 'nt': # Windows
                    os.startfile(str(self.report_path.resolve()))
                elif sys.platform == 'darwin': # macOS
                    subprocess.run(['open', str(self.report_path.resolve())], check=True)
                else: # Linux and other Unix-like systems
                    subprocess.run(['xdg-open', str(self.report_path.resolve())], check=True)
            except Exception as e:
                logging.error(f"Erro ao tentar abrir o relatório: {e}")
                sg.popup_error(f"Não foi possível abrir o arquivo:\n{self.report_path}\n\nErro: {e}", title="Erro")
        else:
            sg.popup_error("Arquivo de relatório não encontrado.", title="Erro")


    def run(self) -> None:
        """Exibe a janela do analisador e gerencia seu loop de eventos."""
        if 'run_analysis' not in self.permissions:
            sg.popup_error("Você não tem permissão para executar análises fiscais.", title="Acesso Negado")
            return

        layout = self._build_layout()
        self.window = sg.Window('Massucatti - Analisador Fiscal', layout, size=(800, 700),
                                finalize=True, element_justification='center', modal=True,
                                icon=self.config.app_icon_path,
                                background_color=self.config.theme_definition.get('BACKGROUND', '#0F172A'))

        status_dot = self.window['-STATUS_DOT-']
        status_dot_id = status_dot.draw_circle((10,10), 8, fill_color='#5A5A5A', line_color='#5A5A5A')

        auth_manager_temp = AuthManager(self.config.base_path / 'database_usuarios.json', self.config.admin_user)

        setup_logging(self.config.base_path, self.window['-OUTPUT-'], self.username)

        initial_files_selected = all(self.window[k].get() for k in ['-SPED_FILE-', '-XML_FOLDER-', '-REGRAS_FILE-'])
        self.window['-START-'].update(disabled= not initial_files_selected or not ('run_analysis' in self.permissions) )


        while True:
            event, values = self.window.read()

            if event == sg.WIN_CLOSED or event == '-SAIR-':
                break
            elif event == '-ADMIN_PANEL-':
                if 'manage_users' in self.permissions:
                    admin_win = AdminWindow(self.config)
                    admin_win.run()
                    auth_manager_temp.reload_users()
                    try:
                        _, _, updated_permissions = auth_manager_temp.authenticate(self.username, "")
                        self.permissions = updated_permissions
                        logging.info(f"Permissões atualizadas para {self.username}: {self.permissions}")
                    except Exception as auth_err:
                        logging.error(f"Erro ao tentar atualizar permissões após admin panel: {auth_err}")

                    if 'manage_users' not in self.permissions and self.window['-ADMIN_PANEL-']:
                        self.window['-ADMIN_PANEL-'].update(visible=False)
                else:
                    sg.popup_error("Acesso negado.", title="Erro")


            elif event in ('-SPED_FILE-', '-XML_FOLDER-', '-REGRAS_FILE-'):
                all_required_files_selected = all(values.get(k) for k in ['-SPED_FILE-', '-XML_FOLDER-', '-REGRAS_FILE-'])
                self.window['-START-'].update(disabled= not all_required_files_selected or not ('run_analysis' in self.permissions) )

            elif event == '-START-':
                if 'run_analysis' not in self.permissions:
                    sg.popup_error("Permissão necessária para iniciar a análise.", title="Acesso Negado")
                    continue

                setup_logging(self.config.base_path, self.window['-OUTPUT-'], self.username)
                self.window['-OUTPUT-'].update('')
                self.window['-START-'].update(disabled=True)
                self.window['-OPEN_REPORT-'].update(visible=False, disabled=True, text='✅ Abrir Relatório')

                status_dot.delete_figure(status_dot_id)
                status_dot_id = status_dot.draw_circle((10,10), 8, fill_color='#F1C40F', line_color='#F1C40F')
                self.window['-STATUS_TEXT-'].update('Status: Iniciando análise...')
                self.window['-PROGRESS_BAR-'].update(0, 100)

                sped_path = Path(values['-SPED_FILE-'])
                xml_path = Path(values['-XML_FOLDER-'])
                regras_path = Path(values['-REGRAS_FILE-'])

                regras_detalhadas_path_str = values.get('-REGRAS_DETALHADAS_PATH-')
                regras_detalhadas_path: Optional[Path] = Path(regras_detalhadas_path_str) if regras_detalhadas_path_str else None

                threading.Thread(target=executar_analise_completa,
                                 args=(sped_path, xml_path, regras_path, self.window, self.username,
                                       self.config.cfop_sem_credito_icms, self.config.cfop_sem_credito_ipi,
                                       self.config.tolerancia_valor,
                                       regras_detalhadas_path
                                       ),
                                 daemon=True).start()

            elif event == '-ADD_RULES_BTN-':
                path = sg.popup_get_file('Selecione o arquivo de Regras Detalhadas', title='Regras Detalhadas (Opcional)', file_types=(("Excel", "*.xlsx;*.xls"),))
                if path:
                    filename = os.path.basename(path)
                    self.window['-REGRAS_DETALHADAS_PATH-'].update(path)
                    self.window['-RULES_STATUS_TEXT-'].update(f'Anexado: {filename}', text_color='#76D7C4')
                    self.window['-ADD_RULES_BTN-'].update('Trocar Regras')


            elif event == '-PROGRESS_UPDATE-':
                progress_data: Tuple[int, int] = values[event]
                if self.window:
                    self.window['-PROGRESS_BAR-'].update(current_count=progress_data[0], max=progress_data[1])
                    if progress_data[1] > 0 :
                        percent = int((progress_data[0] / progress_data[1]) * 100)
                        self.window['-STATUS_TEXT-'].update(f'Status: Processando XMLs... ({percent}%)')


            elif event == '-XML_PARSE_ERROR-':
                sg.popup_warning(f"XML mal formatado ignorado:\n{values[event]}", title="Aviso")


            elif event == '-THREAD_DONE-':
                result_data: Tuple[Path, int] = values[event]
                self.report_path, total_problemas = result_data
                status_msg = (f'Concluído! ({total_problemas} notas com inconsistências)' if total_problemas > 0 else 'Concluído! Nenhuma inconsistência encontrada.')
                if self.window:
                    status_dot.delete_figure(status_dot_id); status_dot_id = status_dot.draw_circle((10,10), 8, fill_color='#2ECC71', line_color='#2ECC71')
                    self.window['-STATUS_TEXT-'].update(f'Status: {status_msg}')
                    self.window['-OPEN_REPORT-'].update(visible=True, disabled=False)
                    self.window['-START-'].update(disabled=not ('run_analysis' in self.permissions))
                sg.popup_ok('Análise de conciliação concluída!', title="Sucesso")


            elif event == '-THREAD_ERROR-':
                error_message = values.get(event, "Erro desconhecido")
                if self.window:
                    status_dot.delete_figure(status_dot_id); status_dot_id = status_dot.draw_circle((10,10), 8, fill_color='#E74C3C', line_color='#E74C3C')
                    self.window['-STATUS_TEXT-'].update('Status: ERRO NA ANÁLISE!')
                    self.window['-START-'].update(disabled=not ('run_analysis' in self.permissions))
                sg.popup_error(f"A análise falhou.\n\nDetalhe: {error_message}", title="Erro na Análise")


            elif event == '-OPEN_REPORT-':
                self._open_report()

        if self.window:
            self.window.close()
            self.window = None
