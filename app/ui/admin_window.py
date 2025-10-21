import FreeSimpleGUI as sg
from typing import Dict, Any

from app.logic.config import ConfigLoader
from app.logic.auth import AuthManager, AVAILABLE_PERMISSIONS

class AdminWindow:
    """Interface para gerenciar usuários, utilizando o AuthManager."""

    def __init__(self, config: ConfigLoader):
        self.config = config
        self.auth_manager = AuthManager(self.config.db_path, self.config.admin_user)
        self.window: sg.Window | None = None
        self.selected_user: str | None = None

    def _save_user_changes(self, values: Dict[str, Any]) -> None:
        """Coleta dados da UI e usa o AuthManager para salvar as alterações."""
        username = self.selected_user if self.selected_user else values['-NEW_USER-'].strip()
        password = values['-NEW_PASS-']
        confirm_password = values['-CONFIRM_PASS-']

        if not username:
            sg.popup_error("Nome de usuário é obrigatório.", title="Erro")
            return

        if password and password != confirm_password:
            sg.popup_error("As senhas não coincidem.", title="Erro")
            return
        if not self.selected_user and not password:
            sg.popup_error("A senha é obrigatória para novos usuários.", title="Erro")
            return

        selected_permissions = [key for key in AVAILABLE_PERMISSIONS if values.get(f'-PERM_{key}-')]

        try:
            self.auth_manager.save_user(username, password or None, selected_permissions)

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
                self.auth_manager.reload_users()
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

        self.window['-NEW_USER_ROW-'].update(visible=False)
        self.window['-EDIT_USER_ROW-'].update(visible=True)
        self.window['-EDIT_USER-'].update(value=username)

        self.window['-NEW_PASS-'].update('')
        self.window['-CONFIRM_PASS-'].update('')
        self.window['-PASS_LABEL-'].update('Nova Senha (deixe em branco para não alterar):')

        for key in AVAILABLE_PERMISSIONS:
            self.window[f'-PERM_{key}-'].update(value=(key in user_permissions), disabled=is_main_admin)

        self.window['-SAVE_BUTTON-'].update(text='Salvar Alterações')
        self.window['-DELETE-'].update(disabled=is_main_admin)

    def _reset_form_to_add_mode(self):
        """Limpa o formulário, preparando-o para adicionar um novo usuário."""
        self.selected_user = None

        self.window['-NEW_USER_ROW-'].update(visible=True)
        self.window['-EDIT_USER_ROW-'].update(visible=False)

        self.window['-NEW_USER-'].update('')
        self.window['-NEW_PASS-'].update('')
        self.window['-CONFIRM_PASS-'].update('')
        self.window['-PASS_LABEL-'].update('Nova Senha:')

        for key in AVAILABLE_PERMISSIONS:
            self.window[f'-PERM_{key}-'].update(value=(key == 'run_analysis'), disabled=False)

        self.window['-SAVE_BUTTON-'].update(text='Adicionar Usuário')
        self.window['-USER_LIST-'].set_value([])
        self.window['-DELETE-'].update(disabled=True)

    def _build_layout(self) -> list:
        """Cria o layout da janela de administração."""
        font = self.config.font_family
        btn_colors = self.config.btn_colors
        theme = self.config.theme_definition

        user_list_col = [
            [sg.Text("Usuários Existentes", background_color=theme['BACKGROUND'], text_color=theme['TEXT'])],
            [sg.Listbox(values=sorted(self.auth_manager.users.keys()), size=(30, 10), key='-USER_LIST-', enable_events=True)],
            [sg.Button('Novo Usuário', key='-NEW_USER_BTN-', font=(font, 10)),
             sg.Button('Excluir', key='-DELETE-', font=(font, 10), button_color=btn_colors['delete']['normal'], disabled=True)]
        ]

        permission_checks = [
            sg.Checkbox(desc, key=f'-PERM_{key}-', default=(key == 'run_analysis'), background_color=theme['BACKGROUND'], text_color=theme['TEXT'])
            for key, desc in AVAILABLE_PERMISSIONS.items()
        ]

        edit_details_col = [
            [sg.Text("Detalhes do Usuário", background_color=theme['BACKGROUND'], text_color=theme['TEXT'])],
            [sg.Column([[sg.Text("Usuário:", size=(12, 1), background_color=theme['BACKGROUND']), sg.Input(key='-NEW_USER-', size=(30, 1))]], key='-NEW_USER_ROW-', background_color=theme['BACKGROUND'])],
            [sg.Column([[sg.Text("Editando:", size=(12, 1), background_color=theme['BACKGROUND']), sg.Input(key='-EDIT_USER-', size=(30, 1), readonly=True, disabled_readonly_background_color='#555')]], key='-EDIT_USER_ROW-', visible=False, background_color=theme['BACKGROUND'])],
            [sg.Text("Nova Senha:", key='-PASS_LABEL-', background_color=theme['BACKGROUND'])],
            [sg.Input(key='-NEW_PASS-', size=(30, 1), password_char='*')],
            [sg.Text("Confirmar Senha:", background_color=theme['BACKGROUND'])],
            [sg.Input(key='-CONFIRM_PASS-', size=(30, 1), password_char='*')],
            [sg.Text("Permissões:", background_color=theme['BACKGROUND'], pad=((0,0),(10,0)))],
            *[[check] for check in permission_checks],
            [sg.VPush(background_color=theme['BACKGROUND'])],
            [sg.Button('Adicionar Usuário', key='-SAVE_BUTTON-', font=(font, 10, 'bold'), button_color=btn_colors['add']['normal'])]
        ]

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
                if values['-USER_LIST-']:
                    self._update_form_for_edit(values['-USER_LIST-'][0])
            elif event == '-NEW_USER_BTN-':
                self._reset_form_to_add_mode()
            elif event == '-SAVE_BUTTON-':
                self._save_user_changes(values)
            elif event == '-DELETE-':
                self._delete_selected_user()

        self.window.close()
