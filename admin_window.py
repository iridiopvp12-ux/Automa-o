import FreeSimpleGUI as sg
from typing import Dict, Any

from app.config import ConfigLoader
# Importa o AuthManager e as permissões disponíveis, centralizando a lógica
from app.auth import AuthManager, AVAILABLE_PERMISSIONS

class AdminWindow:
    """Interface para gerenciar usuários, utilizando o AuthManager."""

    def __init__(self, config: ConfigLoader):
        self.config = config
        # A janela agora usa o AuthManager para todas as operações com usuários
        self.auth_manager = AuthManager(self.config.db_path, self.config.admin_user)
        self.window: sg.Window | None = None
        self.selected_user: str | None = None

    def _save_user_changes(self, values: Dict[str, Any]) -> None:
        """Coleta dados da UI e usa o AuthManager para salvar as alterações."""
        # Se um usuário estiver selecionado, estamos editando. Senão, adicionando.
        username = self.selected_user if self.selected_user else values['-NEW_USER-'].strip()
        password = values['-NEW_PASS-']
        confirm_password = values['-CONFIRM_PASS-']

        if not username:
            sg.popup_error("Nome de usuário é obrigatório.", title="Erro")
            return
        
        # Validação de senha
        if password and password != confirm_password:
            sg.popup_error("As senhas não coincidem.", title="Erro")
            return
        # A senha só é obrigatória ao criar um novo usuário
        if not self.selected_user and not password:
            sg.popup_error("A senha é obrigatória para novos usuários.", title="Erro")
            return

        # Coleta as permissões dos checkboxes
        selected_permissions = [key for key in AVAILABLE_PERMISSIONS if values.get(f'-PERM_{key}-')]
        
        try:
            # Chama o método centralizado do AuthManager para salvar
            self.auth_manager.save_user(username, password or None, selected_permissions)
            
            # Recarrega a lista de usuários no AuthManager e atualiza a UI
            self.auth_manager.reload_users()
            self.window['-USER_LIST-'].update(values=sorted(self.auth_manager.users.keys()))
            self._reset_form_to_add_mode()
            
            sg.popup_ok("Alterações salvas com sucesso!", title="Sucesso")

        except ValueError as e:
            sg.popup_error(str(e), title="Erro de Validação")
        except Exception as e:
            sg.popup_error(f"Ocorreu um erro inesperado ao salvar:\n{e}", title="Erro")

    def _delete_selected_user(self) -> None:
        """Usa o AuthManager para excluir o usuário selecionado."""
        if not self.selected_user:
            sg.popup_error("Nenhum usuário selecionado.", title="Erro")
            return

        try:
            if sg.popup_yes_no(f"Tem certeza que deseja excluir o usuário '{self.selected_user}'?", title="Confirmar Exclusão") == 'Yes':
                self.auth_manager.delete_user(self.selected_user)
                self.auth_manager.reload_users() # Recarrega após a exclusão
                self.window['-USER_LIST-'].update(values=sorted(self.auth_manager.users.keys()))
                self._reset_form_to_add_mode()
                sg.popup("Usuário excluído.", title="Sucesso")
        except ValueError as e:
            sg.popup_error(str(e), title="Ação Proibida")

    def _update_form_for_edit(self, username: str):
        """Preenche o formulário com os dados do usuário para edição."""
        self.selected_user = username
        user_data = self.auth_manager.users.get(username, {})
        user_permissions = user_data.get('permissions', [])
        is_main_admin = (username.lower() == self.config.admin_user.lower())
        
        # Esconde o campo de novo usuário e mostra o campo de edição
        self.window['-NEW_USER_ROW-'].update(visible=False)
        self.window['-EDIT_USER_ROW-'].update(visible=True)
        self.window['-EDIT_USER-'].update(value=username)
        
        # Limpa campos de senha e ajusta o rótulo
        self.window['-NEW_PASS-'].update('')
        self.window['-CONFIRM_PASS-'].update('')
        self.window['-PASS_LABEL-'].update('Nova Senha (deixe em branco para não alterar):')
        
        # Marca os checkboxes de acordo com as permissões do usuário
        # Desabilita a edição de permissões para o admin principal
        for key in AVAILABLE_PERMISSIONS:
            self.window[f'-PERM_{key}-'].update(value=(key in user_permissions), disabled=is_main_admin)

        self.window['-SAVE_BUTTON-'].update(text='Salvar Alterações')
        self.window['-DELETE-'].update(disabled=is_main_admin)

    def _reset_form_to_add_mode(self):
        """Limpa o formulário, preparando-o para adicionar um novo usuário."""
        self.selected_user = None
        
        # Mostra o campo de novo usuário e esconde o de edição
        self.window['-NEW_USER_ROW-'].update(visible=True)
        self.window['-EDIT_USER_ROW-'].update(visible=False)
        
        # Limpa todos os campos de input
        self.window['-NEW_USER-'].update('')
        self.window['-NEW_PASS-'].update('')
        self.window['-CONFIRM_PASS-'].update('')
        self.window['-PASS_LABEL-'].update('Nova Senha:')
        
        # Reseta os checkboxes para o padrão (apenas análise marcada)
        for key in AVAILABLE_PERMISSIONS:
            self.window[f'-PERM_{key}-'].update(value=(key == 'run_analysis'), disabled=False)

        self.window['-SAVE_BUTTON-'].update(text='Adicionar Usuário')
        self.window['-USER_LIST-'].set_value([]) # Limpa a seleção da lista
        self.window['-DELETE-'].update(disabled=True)

    def _build_layout(self) -> list:
        """Cria o layout da janela de administração."""
        font = self.config.font_family
        btn_colors = self.config.btn_colors
        theme = self.config.theme_definition
        
        # Coluna da esquerda com a lista de usuários
        user_list_col = [
            [sg.Text("Usuários Existentes", background_color=theme['BACKGROUND'], text_color=theme['TEXT'])],
            [sg.Listbox(values=sorted(self.auth_manager.users.keys()), size=(30, 10), key='-USER_LIST-', enable_events=True)],
            [sg.Button('Novo Usuário', key='-NEW_USER_BTN-', font=(font, 10)),
             sg.Button('Excluir', key='-DELETE-', font=(font, 10), button_color=btn_colors['delete']['normal'], disabled=True)]
        ]

        # Gera os checkboxes de permissão dinamicamente
        permission_checks = [
            sg.Checkbox(desc, key=f'-PERM_{key}-', default=(key == 'run_analysis'), background_color=theme['BACKGROUND'], text_color=theme['TEXT'])
            for key, desc in AVAILABLE_PERMISSIONS.items()
        ]

        # Coluna da direita com os detalhes para adicionar/editar
        edit_details_col = [
            [sg.Text("Detalhes do Usuário", background_color=theme['BACKGROUND'], text_color=theme['TEXT'])],
            # --- CORREÇÃO: Substitui sg.Row por sg.Column ---
            # Linha para adicionar novo usuário (visível por padrão)
            [sg.Column([[sg.Text("Usuário:", size=(12, 1), background_color=theme['BACKGROUND']), sg.Input(key='-NEW_USER-', size=(30, 1))]], key='-NEW_USER_ROW-', background_color=theme['BACKGROUND'])],
            # Linha para exibir usuário em edição (invisível por padrão)
            [sg.Column([[sg.Text("Editando:", size=(12, 1), background_color=theme['BACKGROUND']), sg.Input(key='-EDIT_USER-', size=(30, 1), readonly=True, disabled_readonly_background_color='#555')]], key='-EDIT_USER_ROW-', visible=False, background_color=theme['BACKGROUND'])],
            # --- FIM DA CORREÇÃO ---
            [sg.Text("Nova Senha:", key='-PASS_LABEL-', background_color=theme['BACKGROUND'])],
            [sg.Input(key='-NEW_PASS-', size=(30, 1), password_char='*')],
            [sg.Text("Confirmar Senha:", background_color=theme['BACKGROUND'])],
            [sg.Input(key='-CONFIRM_PASS-', size=(30, 1), password_char='*')],
            [sg.Text("Permissões:", background_color=theme['BACKGROUND'], pad=((0,0),(10,0)))],
            *[[check] for check in permission_checks],
            [sg.VPush(background_color=theme['BACKGROUND'])],
            [sg.Button('Adicionar Usuário', key='-SAVE_BUTTON-', font=(font, 10, 'bold'), button_color=btn_colors['add']['normal'])]
        ]
        
        # Layout final da janela
        return [
            [sg.Text("Gerenciamento de Usuários", font=(font, 18, 'bold'), justification='center', expand_x=True, background_color=theme['BACKGROUND'])],
            [sg.HorizontalSeparator()],
            [sg.Column(user_list_col, background_color=theme['BACKGROUND']), sg.VerticalSeparator(), sg.Column(edit_details_col, background_color=theme['BACKGROUND'])],
            [sg.HorizontalSeparator()],
            [sg.Push(background_color=theme['BACKGROUND']), sg.Button('Fechar', key='-EXIT-', font=(font, 11), button_color=btn_colors['exit']['normal'])]
        ]

    def run(self) -> None:
        """Exibe a janela e gerencia seu loop de eventos."""
        self.window = sg.Window("Admin - Gerenciar Usuários", self._build_layout(), finalize=True, modal=True, background_color=self.config.theme_definition['BACKGROUND'])
        
        while True:
            event, values = self.window.read()
            if event in (sg.WIN_CLOSED, '-EXIT-'):
                break
            elif event == '-USER_LIST-':
                # Quando um usuário é selecionado na lista, preenche o formulário para edição
                if values['-USER_LIST-']:
                    self._update_form_for_edit(values['-USER_LIST-'][0])
            elif event == '-NEW_USER_BTN-':
                # Limpa o formulário para adicionar um novo usuário
                self._reset_form_to_add_mode()
            elif event == '-SAVE_BUTTON-':
                # Salva um usuário novo ou as alterações de um existente
                self._save_user_changes(values)
            elif event == '-DELETE-':
                # Exclui o usuário que está selecionado
                self._delete_selected_user()

        self.window.close()

