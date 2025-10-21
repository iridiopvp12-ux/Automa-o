import sys
from pathlib import Path

# Adiciona a pasta raiz do projeto ao sys.path para garantir que o módulo 'app' seja encontrado
sys.path.append(str(Path(__file__).parent.absolute()))

import FreeSimpleGUI as sg
import json

# Importa as classes da nova estrutura, dentro da pasta 'app'
from app.logic.config import ConfigLoader
from app.ui.login_window import LoginWindow
from app.ui.menu_window import MenuWindow

class App:
    """
    Classe principal que gerencia o ciclo de vida e o fluxo da aplicação.
    """
    def __init__(self) -> None:
        """Inicializa a aplicação, carregando configurações e definindo o tema."""
        self.config: ConfigLoader | None = None
        self.username: str | None = None

        try:
            # Carrega a configuração
            self.config = ConfigLoader()

            # Define o tema globalmente ANTES de criar qualquer janela
            sg.theme_add_new(self.config.theme_name, self.config.theme_definition)
            sg.theme(self.config.theme_name)

        except FileNotFoundError:
            sg.popup_error(
                f"Erro Crítico: 'config.json' não encontrado.\n"
                f"Por favor, certifique-se que o arquivo está na pasta: {Path.cwd()}",
                title="Erro de Configuração"
            )
            sys.exit(1)
        except json.JSONDecodeError:
            sg.popup_error(
                f"Erro Crítico: 'config.json' está mal formatado.\n"
                f"Por favor, valide o conteúdo do arquivo JSON.",
                title="Erro de Configuração"
            )
            sys.exit(1)
        except Exception as e:
            sg.popup_error(f"Ocorreu um erro inesperado ao iniciar: {e}", title="Erro Inesperado")
            sys.exit(1)

    def run(self) -> None:
        """
        Executa o loop principal da aplicação, gerenciando a transição
        entre as janelas de Login e Menu.
        """
        if not self.config:
            # Verificação de segurança, embora o __init__ já deva ter tratado
            sg.popup_error("A configuração não foi carregada. Saindo.")
            return

        while True:
            # 1. Mostra a Janela de Login
            login_win = LoginWindow(self.config)
            self.username = login_win.run()

            if not self.username:
                # Usuário fechou a janela de login, encerra a aplicação
                break

            # 2. Mostra a Janela do Menu
            menu_win = MenuWindow(self.config, self.username)
            wants_to_logout = menu_win.run()

            if not wants_to_logout:
                # Usuário fechou a janela do menu, encerra a aplicação
                break

            # Se wants_to_logout for True, o loop reinicia,
            # voltando para a janela de login.

        print("Aplicação encerrada.")

if __name__ == "__main__":
    app = App()
    app.run()
