# automacao_window.py
import FreeSimpleGUI as sg
import threading
import logging
import shutil
from typing import List, Tuple
from pathlib import Path

from app.config import ConfigLoader
# Importa as funções de lógica que vamos precisar
from app.automacao_logic import (
    setup_driver, 
    login, 
    processar_um_cnpj, 
    TIMEOUT_PRINCIPAL
)
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait

# Handler de logging (sem alterações)
class MultilineLogHandler(logging.Handler):
    """Um handler de logging que envia logs para um elemento sg.Multiline."""
    def __init__(self, multiline_element: sg.Multiline):
        super().__init__()
        self.multiline = multiline_element
        self.setFormatter(logging.Formatter('[%(asctime)s] %(message)s', '%H:%M:%S'))

    def emit(self, record: logging.LogRecord) -> None:
        """Envia o log formatado para o elemento Multiline."""
        try:
            msg = self.format(record)
            self.multiline.print(msg, text_color='white')
        except Exception:
            pass

class AutomacaoWindow:
    """Encapsula a janela de Automação de Linhares (agora interativa)."""
    
    def __init__(self, config: ConfigLoader, username: str):
        self.config = config
        self.username = username
        self.window: sg.Window | None = None
        self.font_family = self.config.font_family
        self.log_handler: MultilineLogHandler | None = None
        
        # --- Novos atributos para gerenciar o estado ---
        self.driver: webdriver.Chrome | None = None
        self.wait: WebDriverWait | None = None
        self.datas_salvas: dict = {}
        self.base_download_path: Path | None = None
        self.final_output_path: Path | None = None
        # --- Fim dos novos atributos ---

    def _build_layout(self) -> List[List[sg.Element]]:
        """Cria o layout da janela, agora com colunas dinâmicas."""
        
        btn_main = self.config.btn_colors.get('main', {})
        btn_exit = self.config.btn_colors.get('exit', {})
        btn_action = self.config.btn_colors.get('action', {'normal': '#008000', 'hover': '#009900', 'disabled': '#4A4A4A'}) # Cor verde

        # --- Coluna 1: Setup (Login e Datas) ---
        col_setup = [
            [sg.Text('Login (Usuário):', size=(15, 1), font=(self.font_family, 10)), 
             sg.InputText(key='-LOGIN-', font=(self.font_family, 10), expand_x=True)],
            
            [sg.Text('Senha:', size=(15, 1), font=(self.font_family, 10)), 
             sg.InputText(key='-SENHA-', password_char='*', font=(self.font_family, 10), expand_x=True)],
            
            [sg.HorizontalSeparator()],
            
            [sg.Text('Data de Início:', size=(15, 1), font=(self.font_family, 10)), 
             sg.InputText(key='-DATA_INICIO-', size=(12,1), font=(self.font_family, 10)), 
             sg.CalendarButton('Calendário', target='-DATA_INICIO-', format='%d/%m/%Y', font=(self.font_family, 9))],
            
            [sg.Text('Data de Fim:', size=(15, 1), font=(self.font_family, 10)), 
             sg.InputText(key='-DATA_FIM-', size=(12,1), font=(self.font_family, 10)), 
             sg.CalendarButton('Calendário', target='-DATA_FIM-', format='%d/%m/%Y', font=(self.font_family, 9))],
            
            [sg.HorizontalSeparator()],
            
            [sg.Button('🚀 CONECTAR E INICIAR', key='-START-', 
                        font=(self.font_family, 14, 'bold'), size=(35, 2), expand_x=True,
                        button_color=btn_main.get('normal', '#007ACC'),
                        mouseover_colors=btn_main.get('hover', '#0099FF'),
                        disabled_button_color=('#FAFAFA', btn_main.get('disabled', '#4A4A4A')))]
        ]

        # --- Coluna 2: Processamento (CNPJ um por um) ---
        col_process = [
            [sg.Text('Datas Salvas:', font=(self.font_family, 10)),
             sg.Text('', key='-DATAS_INFO-', font=(self.font_family, 10, 'bold'), expand_x=True)],
            
            [sg.HorizontalSeparator()],
            
            [sg.Text('Próximo CNPJ:', size=(15, 1), font=(self.font_family, 10)), 
             sg.InputText(key='-CNPJ_UNICO-', font=(self.font_family, 10), expand_x=True)],
            
            [sg.Button('▶ PROCESSAR CNPJ', key='-PROCESSAR-', 
                        font=(self.font_family, 14, 'bold'), size=(35, 2), expand_x=True,
                        button_color=btn_action.get('normal'),
                        mouseover_colors=btn_action.get('hover'),
                        disabled_button_color=('#FAFAFA', btn_action.get('disabled')))]
        ]

        # --- Layout Principal ---
        layout = [
            [sg.Text('Automação Fiscal - NF Linhares', font=(self.font_family, 20, 'bold'), justification='center', expand_x=True, pad=((0,0),(15,10)))],
            
            # As duas colunas. A de processamento começa escondida.
            [sg.Column(col_setup, key='-COL_SETUP-', visible=True),
             sg.Column(col_process, key='-COL_PROCESS-', visible=False)],
            
            [sg.VPush()],
            
            [sg.Text('Progresso:', font=(self.font_family, 12))],
            [sg.Multiline(size=(90, 15), key='-OUTPUT-', background_color='#212121', 
                          text_color='#E0E0E0', disabled=True, autoscroll=True, 
                          font=(self.font_family, 9), expand_x=True, expand_y=True)],
            
            [sg.Push(), 
             sg.Button('❌ SAIR', key='-SAIR-', 
                       font=(self.font_family, 11, 'bold'),
                       button_color=btn_exit.get('normal', '#C70039'),
                       mouseover_colors=btn_exit.get('hover', '#FF5733'))]
        ]
        return layout

    def run(self) -> None:
        """Exibe a janela de automação e gerencia seu loop de eventos."""
        
        layout = self._build_layout()
        self.window = sg.Window('Automação Linhares', layout, size=(700, 650), 
                                finalize=True, modal=True, resizable=True)

        # Configura os caminhos de pasta
        self.base_download_path = self.config.base_path / "temp_downloads_automacao"
        self.final_output_path = self.config.base_path / "Arquivos Fiscais Baixados"

        while True:
            event, values = self.window.read()
            
            if event == sg.WIN_CLOSED or event == '-SAIR-':
                self._cleanup() # Limpa o driver e as pastas
                break
            
            if event == '-START-':
                required_keys = ['-LOGIN-', '-SENHA-', '-DATA_INICIO-', '-DATA_FIM-']
                if not all(values[k] for k in required_keys):
                    sg.popup_error('Todos os campos (Login, Senha e Datas) devem ser preenchidos.')
                    continue

                self.window['-OUTPUT-'].update('') # Limpa o log
                self.window['-START-'].update(disabled=True)
                
                # Salva os valores para a thread
                self.datas_salvas = {
                    "data_inicio": values['-DATA_INICIO-'],
                    "data_fim": values['-DATA_FIM-']
                }
                thread_args = {
                    "login_user": values['-LOGIN-'],
                    "login_pass": values['-SENHA-']
                }
                
                # Roda a lógica de CONEXÃO em outra Thread
                threading.Thread(
                    target=self._thread_conectar, 
                    args=(thread_args,), 
                    daemon=True
                ).start()

            if event == '-CONNECT-DONE-':
                success, message = values[event]
                if success:
                    # Sucesso! Muda a interface
                    self.window['-COL_SETUP-'].update(visible=False)
                    self.window['-COL_PROCESS-'].update(visible=True)
                    self.window['-DATAS_INFO-'].update(f"{self.datas_salvas['data_inicio']} até {self.datas_salvas['data_fim']}")
                    self.window['-CNPJ_UNICO-'].set_focus()
                else:
                    # Falha no login/setup
                    sg.popup_error(message, title="Erro na Conexão")
                    self.window['-START-'].update(disabled=False) # Habilita para tentar de novo
                    self._cleanup() # Garante que o driver (se houver) foi fechado

            if event == '-PROCESSAR-':
                cnpj_input = values['-CNPJ_UNICO-']
                if not cnpj_input:
                    sg.popup_error('O campo CNPJ deve ser preenchido.')
                    continue
                
                self.window['-PROCESSAR-'].update(disabled=True)
                
                # Roda a lógica de PROCESSAMENTO em outra Thread
                threading.Thread(
                    target=self._thread_processar_cnpj, 
                    args=(cnpj_input,), 
                    daemon=True
                ).start()

            if event == '-PROCESS-DONE-':
                # Simplesmente re-habilita o botão e limpa o campo
                self.window['-PROCESSAR-'].update(disabled=False)
                self.window['-CNPJ_UNICO-'].update('')
                self.window['-CNPJ_UNICO-'].set_focus()
                
                success, message = values[event]
                if not success:
                    # Mostra pop-up se deu erro, mas continua
                    sg.popup_error(message, title="Erro no Processamento")

        self.window.close()

    def _setup_logging(self) -> logging.Logger:
        """Configura o logger para enviar para a interface."""
        if self.window is None: 
            raise ConnectionError("A janela não está inicializada.")
            
        logger = logging.getLogger() # Pega o logger raiz
        logger.setLevel(logging.INFO) 
        
        # Remove handlers antigos (se existirem)
        if self.log_handler:
            logger.removeHandler(self.log_handler)
            
        self.log_handler = MultilineLogHandler(self.window['-OUTPUT-'])
        logger.addHandler(self.log_handler)
        return logger

    def _cleanup_logging(self, logger: logging.Logger) -> None:
        """Remove o handler da interface."""
        if self.log_handler:
            logger.removeHandler(self.log_handler)
            self.log_handler = None

    def _thread_conectar(self, thread_args: dict) -> None:
        """Thread para configurar o driver e fazer login."""
        if self.window is None: return
        logger = self._setup_logging()
        
        try:
            # Limpa a pasta de download temporária
            if self.base_download_path.exists(): shutil.rmtree(self.base_download_path)
            self.base_download_path.mkdir(exist_ok=True)
            self.final_output_path.mkdir(exist_ok=True) # Garante que a pasta de saída existe
            
            # 1. Configurar Driver
            self.driver = setup_driver(str(self.base_download_path))
            self.wait = WebDriverWait(self.driver, TIMEOUT_PRINCIPAL)
            
            # 2. Fazer Login
            login(self.driver, self.wait, thread_args["login_user"], thread_args["login_pass"])
            
            # Envia o resultado de volta para o loop principal
            self.window.write_event_value('-CONNECT-DONE-', (True, "Conectado com sucesso"))
            
        except Exception as e:
            logging.exception("Erro não capturado na thread de conexão.")
            self.window.write_event_value('-CONNECT-DONE-', (False, f"Erro ao conectar: {e}"))
        finally:
            self._cleanup_logging(logger)

    def _thread_processar_cnpj(self, cnpj_input: str) -> None:
        """Thread para processar um único CNPJ."""
        if self.window is None or self.driver is None or self.wait is None:
            return
            
        logger = self._setup_logging()
        
        try:
            # Chama a lógica principal do outro arquivo
            success, message = processar_um_cnpj(
                driver=self.driver,
                wait=self.wait,
                cnpj_doc=cnpj_input,
                data_inicio=self.datas_salvas["data_inicio"],
                data_fim=self.datas_salvas["data_fim"],
                base_download_path_str=str(self.base_download_path),
                final_output_path_obj=self.final_output_path
            )
            self.window.write_event_value('-PROCESS-DONE-', (success, message))
            
        except Exception as e:
            logging.exception("Erro não capturado na thread de processamento.")
            self.window.write_event_value('-PROCESS-DONE-', (False, f"Erro inesperado: {e}"))
        finally:
            self._cleanup_logging(logger)

    def _cleanup(self) -> None:
        """Fecha o driver e limpa a pasta temp."""
        logger = logging.getLogger()
        if self.driver: 
            self.driver.quit()
            self.driver = None
            logger.info(">>> Navegador fechado.")
        if self.base_download_path and self.base_download_path.exists(): 
            try:
                shutil.rmtree(self.base_download_path)
                logger.info(">>> Pasta temporária limpa.")
            except Exception as e:
                logger.warning(f"Não foi possível limpar a pasta temporária: {e}")