import FreeSimpleGUI as sg
from typing import Optional

from app.config import ConfigLoader
# Importa a nova classe em vez das funções antigas
from app.auth import AuthManager

class LoginWindow:
    """Encapsula a criação e o loop de eventos da janela de Login."""
    
    def __init__(self, config: ConfigLoader):
        """
        Inicializa a janela de login.

        Args:
            config: O objeto ConfigLoader carregado.
        """
        self.config = config
        self.window: sg.Window | None = None
    
    def _build_layout(self) -> list:
        """
        Cria o layout da janela de login.
        """
        font_family = self.config.font_family
        
        BG_COLOR = self.config.theme_definition.get('BACKGROUND', '#0F172A')
        TEXT_COLOR = self.config.theme_definition.get('TEXT', '#FAFAFA')
        
        layout = [
            [sg.VPush(background_color=BG_COLOR)],
            
            [sg.Text('Massucatti Contadores', font=(font_family, 26, 'bold'), 
                     pad=((0,0),(0,10)), background_color=BG_COLOR, text_color=TEXT_COLOR)],
            
            [sg.Text('Por favor, faça o login para continuar.', 
                     font=(font_family, 12), justification='center', expand_x=True, 
                     pad=((0,0),(0,30)), background_color=BG_COLOR, text_color=TEXT_COLOR)],
            
            [sg.Column([
                [sg.Text('Usuário:', size=(8, 1), font=(font_family, 11), justification='right', 
                         background_color=BG_COLOR, text_color=TEXT_COLOR),
                 sg.Input(key='-USUARIO-', size=(30, 1), font=(font_family, 11))],
                
                [sg.Text('Senha:', size=(8, 1), font=(font_family, 11), justification='right', 
                         background_color=BG_COLOR, text_color=TEXT_COLOR),
                 sg.Input(key='-SENHA-', size=(30, 1), font=(font_family, 11), password_char='*')]
            ], background_color=BG_COLOR, element_justification='center')],
            
            [sg.VPush(background_color=BG_COLOR)],
            [sg.Button('Entrar', key='-LOGIN-', size=(25, 2), font=(font_family, 14, 'bold'), 
                       bind_return_key=True, tooltip='Clique para fazer login')], 
            [sg.VPush(background_color=BG_COLOR)]
        ]
        return layout

    def run(self) -> Optional[str]:
        """
        Exibe a janela de login e gerencia seu loop de eventos.

        Returns:
            O nome do usuário logado em caso de sucesso, ou None se o usuário fechar.
        """
        layout = self._build_layout()
        
        self.window = sg.Window('Massucatti Contadores - Acesso', layout, size=(500, 400),
                                element_justification='center', finalize=True,
                                background_color=self.config.theme_definition.get('BACKGROUND', '#0F172A'),
                                icon=self.config.app_icon_path)
        
        auth_manager = AuthManager(self.config.db_path, self.config.admin_user)
        
        usuario_logado: Optional[str] = None
        
        while True:
            event, values = self.window.read()
            
            if event == sg.WIN_CLOSED:
                break

            if event == '-LOGIN-':
                usuario_digitado: str = values.get('-USUARIO-', '').strip()
                senha_digitada: str = values.get('-SENHA-', '')
                
                if not usuario_digitado or not senha_digitada:
                    sg.popup_error("Usuário e Senha são obrigatórios.")
                    continue

                # --- LÓGICA DE PRIMEIRO ACESSO ---
                # Verifica se o banco de dados está "vazio" (só tem o admin em memória)
                # e se o usuário que está tentando logar é o admin principal.
                is_first_setup = (
                    len(auth_manager.users) == 1 and 
                    self.config.admin_user.lower() in auth_manager.users and
                    usuario_digitado.lower() == self.config.admin_user.lower()
                )

                if is_first_setup:
                    sg.popup_ok(
                        f"Bem-vindo, {self.config.admin_user}!\n\n"
                        "Como este é o primeiro acesso, a senha que você digitou será definida como a senha de administrador.",
                        title="Configuração Inicial"
                    )
                    # Adiciona o admin com a senha digitada e todas as permissões
                    auth_manager.add_user(
                        username=usuario_digitado,
                        password=senha_digitada,
                        permissions=['run_analysis', 'manage_users']
                    )
                    usuario_logado = usuario_digitado
                    break
                else:
                    # --- LÓGICA NORMAL DE AUTENTICAÇÃO ---
                    success, username, _ = auth_manager.authenticate(usuario_digitado, senha_digitada)
                    
                    if success:
                        usuario_logado = username # Armazena o nome de usuário retornado
                        break # Sai do loop de login
                    else:
                        sg.popup_error('Usuário ou Senha inválidos.')

        self.window.close()
        return usuario_logado

