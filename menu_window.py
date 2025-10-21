import FreeSimpleGUI as sg
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
import importlib

from app.config import ConfigLoader
# --- CORREÇÃO AQUI ---
# O nome da classe em auth.py é 'AuthManager', não 'Authenticator'.
from app.auth import AuthManager

class MenuWindow:
    """Encapsula a criação e o loop de eventos da janela do Menu Principal."""
    
    def __init__(self, config: ConfigLoader, username: str):
        self.config = config
        self.username = username
        self.window: sg.Window | None = None
        self.card_em_hover: Optional[str] = None
        self.is_admin = self.username.lower() == self.config.admin_user.lower()

        # Busca as permissões do usuário para passar para as outras janelas
        try:
            auth = AuthManager(self.config.base_path / 'database_usuarios.json', self.config.admin_user)
            # Usamos "" (senha vazia) pois a autenticação já foi feita.
            # Só queremos LER as permissões do usuário logado.
            _, _, self.permissions = auth.authenticate(self.username, "")
        except Exception as e:
            print(f"Erro ao carregar permissões no menu para {self.username}: {e}")
            self.permissions = [] # Define permissões vazias se houver erro

        self.ferramentas_map: Dict[str, Tuple[str, str]] = {
            "-ANALISADOR-": ("app.ui.analyzer_window", "AnalyzerWindow"),
            "-AUTOMA_LHS-": ("app.ui.automacao_window", "AutomacaoWindow"),
            "-ADMIN_MENU-": ("app.ui.admin_menu_window", "AdminMenuWindow"), 
        }
        self.chaves_cards_validas = ['-ANALISADOR-', '-AUTOMA_LHS-', '-FERRAMENTA_3-', '-ADMIN_MENU-']

    def _create_card(self, titulo: str, descricao: str, key: str) -> sg.Column:
        """Cria um 'card' de ferramenta clicável."""
        CARD_SIZE: Tuple[int, int] = (220, 150) 
        INITIALS_FONT_SIZE: int = 18          
        
        COLOR_NORMAL: str = self.config.theme_definition.get('INPUT', '#1E293B')
        COLOR_HOVER: str = self.config.btn_colors.get('main', {}).get('normal', '#005283')
        TEXT_COLOR: str = self.config.theme_definition.get('TEXT', '#FAFAFA')
        INITIALS_COLOR: str = self.config.btn_colors.get('admin', {}).get('normal', '#a9dfee')
        
        font_family = self.config.font_family

        elemento_fallback = [
            sg.Text(titulo[:2].upper(), font=(font_family, INITIALS_FONT_SIZE, 'bold'), 
                    background_color=COLOR_NORMAL, text_color=INITIALS_COLOR, 
                    justification='center', expand_x=True, 
                    pad=((5, 5), (10, 5)), 
                    key=f'ICON_{key}', enable_events=True,
                    tooltip=f'Abrir ferramenta: {titulo}') 
        ]
        
        layout_card = [
             elemento_fallback, 
            [sg.Text(titulo, font=(font_family, 14, 'bold'), 
                     background_color=COLOR_NORMAL, 
                     text_color=TEXT_COLOR, 
                     justification='center', expand_x=True, pad=((5, 5), (5, 5)), 
                     key=f'TITLE_{key}', enable_events=True)],
            [sg.Text(descricao, font=(font_family, 9), 
                     background_color=COLOR_NORMAL,
                     text_color=TEXT_COLOR, 
                     justification='center', expand_x=True, size=(30, 2),
                     pad=((10, 10), (5, 10)), key=f'DESC_{key}', enable_events=True)]
        ]

        return sg.Column(layout_card, size=CARD_SIZE, key=key, background_color=COLOR_NORMAL,
                         pad=(10, 10), 
                         element_justification='center', 
                         vertical_alignment='center',   
                         metadata={'color_normal': COLOR_NORMAL,
                                   'color_hover': COLOR_HOVER,
                                   'filhos': [f'ICON_{key}', f'TITLE_{key}', f'DESC_{key}']} 
                         )

    def _build_layout(self) -> List[List[sg.Element]]:
        """Cria o layout da janela do menu principal."""
        card_analisador = self._create_card("Analisador Fiscal", "Concilia SPED vs XML.", "-ANALISADOR-")
        card_automacao_lhs = self._create_card("Automação Linhares", "Portal da prefeitura.", "-AUTOMA_LHS-")
        card_placeholder_2 = self._create_card("Ferramenta Futura", "Próxima ferramenta.", "-FERRAMENTA_3-")
        card_admin = self._create_card("Painel Admin", "Usuários e Logs.", "-ADMIN_MENU-") if self.is_admin else None

        layout_cards_linha1 = [card_analisador, card_automacao_lhs, card_placeholder_2]
        layout_cards = [layout_cards_linha1]
        if card_admin: layout_cards.append([card_admin]) 
        layout_cards.append([sg.VPush()])

        BG_COLOR = self.config.theme_definition.get('BACKGROUND', '#0F172A')
        TEXT_COLOR = self.config.theme_definition.get('TEXT', '#FAFAFA')
        btn_exit_colors = self.config.btn_colors.get('exit', {})
        
        header_line = [
            sg.Text(f'Bem-vindo, {self.username}!', font=(self.config.font_family, 22, 'bold'), 
                    background_color=BG_COLOR, text_color=TEXT_COLOR, justification='left', 
                    pad=((20, 20), (20, 5)), key='-WELCOME_TEXT-'),
             sg.Push(),
             sg.Button('Logout (Sair)', key='-LOGOUT-', size=(15, 2), font=(self.config.font_family, 11), 
                       button_color=btn_exit_colors.get('normal', '#4B5563'),
                       mouseover_colors=btn_exit_colors.get('hover', '#6B7280'),
                       pad=((20, 20), (20, 5)), 
                       tooltip='Encerrar sessão e voltar para a tela de login')] 

        layout_principal = [
            header_line,
            [sg.Text('Selecione a ferramenta que deseja usar:', font=(self.config.font_family, 12), 
                     background_color=BG_COLOR, text_color=TEXT_COLOR, pad=((20, 20), (0, 20)))],
            [sg.HorizontalSeparator(pad=((0, 0), (0, 15)))],
            [sg.Column(layout_cards, expand_x=True, expand_y=True, pad=(20, 10), 
                       vertical_alignment='top', element_justification='center')] 
        ]
        return layout_principal

    def _handle_hover(self, event: str) -> None:
        """Gerencia os eventos de hover do mouse sobre os cards."""
        if self.window is None: return
        chave_base_evento = event.split('+')[0]
        if '_' in chave_base_evento and (chave_base_evento.startswith('ICON_') or chave_base_evento.startswith('TITLE_') or chave_base_evento.startswith('DESC_')):
            try: chave_base_evento = chave_base_evento.split('_', 1)[1]
            except Exception: pass 
        if event.endswith('+ENTER+'):
            if chave_base_evento in self.chaves_cards_validas:
                self.card_em_hover = chave_base_evento
                card = self.window[self.card_em_hover]
                card.update(background_color=card.metadata['color_hover'])
                for filho_key in card.metadata['filhos']:
                    try: self.window[filho_key].update(background_color=card.metadata['color_hover'])
                    except: pass 
        elif event.endswith('+EXIT+'):
            if chave_base_evento in self.chaves_cards_validas and chave_base_evento == self.card_em_hover:
                card = self.window[self.card_em_hover]
                card.update(background_color=card.metadata['color_normal'])
                for filho_key in card.metadata['filhos']:
                    try: self.window[filho_key].update(background_color=card.metadata['color_normal'])
                    except: pass
                self.card_em_hover = None

    def _handle_click(self, event: str) -> None:
        """Gerencia os eventos de clique, importando as janelas dinamicamente."""
        if self.window is None: return

        chave_base_evento = event
        if '_' in chave_base_evento and (chave_base_evento.startswith('ICON_') or chave_base_evento.startswith('TITLE_') or chave_base_evento.startswith('DESC_')):
            try: chave_base_evento = chave_base_evento.split('_', 1)[1]
            except Exception: pass
        
        if chave_base_evento in self.ferramentas_map:
            module_path, class_name = self.ferramentas_map[chave_base_evento]
            
            try:
                module = importlib.import_module(module_path)
                Window_Class = getattr(module, class_name)
                
                self.window.hide()
                
                # --- CORREÇÃO: Passar os argumentos corretos para cada janela ---
                if class_name == "AnalyzerWindow":
                    # AnalyzerWindow precisa de 3 argumentos: config, username, e a lista de permissões
                    ferramenta_window = Window_Class(self.config, self.username, self.permissions)
                else:
                    # As outras janelas (por enquanto) só precisam de config e username
                    ferramenta_window = Window_Class(self.config, self.username) 

                ferramenta_window.run()
                self.window.un_hide()

                if self.card_em_hover:
                    try:
                        card = self.window[self.card_em_hover]
                        card.update(background_color=card.metadata['color_normal'])
                        for filho_key in card.metadata['filhos']:
                            try: self.window[filho_key].update(background_color=card.metadata['color_normal'])
                            except: pass
                    except Exception: pass
                    self.card_em_hover = None

            except (ImportError, AttributeError) as e:
                sg.popup_error(f"Não foi possível carregar o módulo da ferramenta:\n{e}", title="Erro de Carregamento")
            
            except TypeError as e:
                sg.popup_error(f"Erro ao criar a janela (TypeError):\n{e}\n\nIsso geralmente significa que os argumentos passados para a janela (como 'permissions') estão incorretos.", title="Erro de Instanciação")
        
        elif chave_base_evento in self.chaves_cards_validas:
            sg.popup_no_wait("Esta ferramenta ainda está em desenvolvimento.", 
                             title="Em Breve", 
                             background_color=self.config.theme_definition.get('BACKGROUND', '#0F172A'),
                             text_color=self.config.theme_definition.get('TEXT', '#FAFAFA'))

    def run(self) -> bool:
        """Exibe a janela do menu e gerencia seu loop de eventos."""
        layout = self._build_layout()
        window_height = 400 
        if self.is_admin: window_height = 550 
        self.window = sg.Window('Massucatti - Hub de Ferramentas', layout, size=(900, window_height),
                                element_justification='center', 
                                finalize=True, 
                                resizable=True,
                                icon=self.config.app_icon_path)
        wants_to_logout = False
        while True:
            event, values = self.window.read()
            if event == sg.WIN_CLOSED:
                wants_to_logout = False; break
            if event == '-LOGOUT-':
                wants_to_logout = True; break
            if '+' in event: self._handle_hover(event)
            else: self._handle_click(event)
        self.window.close()
        return wants_to_logout
