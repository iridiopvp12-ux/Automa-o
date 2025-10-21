# app/app_controller.py (CÓDIGO COMPLETO COM PERMISSÕES)

import sys
import FreeSimpleGUI as sg
from pathlib import Path
import json
from typing import List, Optional # Adicionado List, Optional

# --- Bloco de Segurança de Importação ---
# Garante que o Python encontre o pacote 'app'
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# --- Importações da Estrutura da Aplicação ---
from app.config import ConfigLoader
# Modifique esta linha para importar o nome correto do seu autenticador
# Pode ser Authenticator, AuthManager ou outro
from app.auth import Authenticator # Assumindo que o nome da classe é Authenticator
from app.ui.login_window import LoginWindow
from app.ui.menu_window import MenuWindow
from app.ui.analyzer_window import AnalyzerWindow
from app.ui.admin_window import AdminWindow

class AppController:
    """
    Classe principal que gerencia o ciclo de vida e o fluxo da aplicação.
    """
    def __init__(self) -> None:
        """Inicializa a aplicação, carregando configurações e definindo o tema."""
        self.config: ConfigLoader | None = None
        self.logged_in_user: str | None = None
        self.user_permissions: List[str] = [] # <-- ADICIONADO para guardar permissões

        try:
            # Carrega a configuração a partir de config.json
            self.config = ConfigLoader()

            # Define o tema globalmente ANTES de criar qualquer janela
            sg.theme(self.config.theme_name)

        except (FileNotFoundError, json.JSONDecodeError, Exception) as e:
            # Lida com erros de configuração de forma mais genérica
            error_title = "Erro de Configuração"
            error_message = f"Ocorreu um problema ao carregar 'config.json'.\n\nDetalhes: {e}"
            sg.popup_error(error_message, title=error_title)
            sys.exit(1)

        # O Authenticator pode ser inicializado aqui, pois depende da config
        # Use o nome correto da classe importada
        self.authenticator = Authenticator(self.config)

    def run(self) -> None:
        """
        Executa o loop principal da aplicação, gerenciando a transição
        entre as janelas de Login, Menu e Ferramentas.
        """
        if not self.config:
            sg.popup_error("A configuração não foi carregada. A aplicação será encerrada.", title="Erro Fatal")
            return

        while True:
            # 1. Mostra a Janela de Login e captura usuário E permissões
            login_win = LoginWindow(self.config, self.authenticator)

            # --- MODIFICAÇÃO AQUI ---
            # Chama run() e recebe os dois valores retornados (assumindo que LoginWindow.run foi modificado)
            self.logged_in_user, self.user_permissions = login_win.run()
            # --- FIM DA MODIFICAÇÃO ---


            # Se o usuário fechou a janela de login, encerra a aplicação
            if not self.logged_in_user:
                break

            # 2. Mostra a Janela do Menu
            # (Poderíamos passar permissões aqui também se o menu precisasse delas)
            menu_win = MenuWindow(self.config, self.logged_in_user) # Por enquanto, sem passar permissões para o menu
            chosen_tool = menu_win.run()

            # Se o usuário fechou a janela do menu, encerra a aplicação
            if chosen_tool is None:
                break

            # Se o usuário fez logout, reseta usuário e permissões e volta pro login
            if chosen_tool == 'LOGOUT':
                self.logged_in_user = None
                self.user_permissions = [] # <-- Limpa permissões no logout
                continue

            # 3. Lança a ferramenta escolhida
            self._launch_tool(chosen_tool)

        print("Aplicação encerrada.")

    def _launch_tool(self, tool_key: str) -> None:
        """Inicia a janela da ferramenta selecionada pelo usuário."""
        if not self.logged_in_user or not self.config: # Adicionado check self.config
            sg.popup_error("Erro de autenticação ou configuração. Nenhum usuário logado ou config inválida.", title="Erro")
            return

        print(f"Iniciando ferramenta: {tool_key} com permissões: {self.user_permissions}") # Log para debug

        if tool_key == '-ANALISADOR-':
            # --- MODIFICAÇÃO AQUI ---
            # Passa as permissões armazenadas para a AnalyzerWindow
            # (Assume que AnalyzerWindow.__init__ foi modificado para aceitar permissions)
            analyzer = AnalyzerWindow(self.config, self.logged_in_user, self.user_permissions)
            analyzer.run()
            # --- FIM DA MODIFICAÇÃO ---

        elif tool_key == '-ADMIN_PANEL-':
             # --- MODIFICAÇÃO AQUI ---
             # Usa a lista de permissões em vez de comparar com config.admin_user
             if 'manage_users' in self.user_permissions:
                admin_win = AdminWindow(self.config)
                admin_win.run()
                # Opcional: Recarregar usuários no authenticator caso admin mude algo
                self.authenticator.reload_users()
             else:
                sg.popup_notify("Você não tem permissão para gerenciar usuários.", title="Acesso Negado")
             # --- FIM DA MODIFICAÇÃO ---

        else:
            sg.popup_no_wait("Esta ferramenta ainda está em desenvolvimento.",
                             title="Em Breve",
                             background_color=sg.theme_background_color(),
                             text_color=sg.theme_text_color())

# --- Ponto de Entrada da Aplicação ---
if __name__ == '__main__':
    # Cria uma instância do controlador e inicia a aplicação
    controller = AppController()
    controller.run()