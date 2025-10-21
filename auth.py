# app/auth.py (Final com Gerenciamento Completo)

import json
import logging
from pathlib import Path
import bcrypt
from typing import Dict, List, Tuple, Optional, Any

# --- ADIÇÃO: Centraliza a definição de permissões aqui ---
AVAILABLE_PERMISSIONS = {
    'run_analysis': 'Executar Análise Fiscal',
    'manage_users': 'Gerenciar Usuários'
}

class AuthManager:
    """Gerencia o carregamento, validação, adição, edição e permissões de usuários."""

    def __init__(self, users_file: Path, admin_user: str):
        self.users_file = users_file
        self.admin_user = admin_user.lower()
        self.users: Dict[str, Dict[str, Any]] = self._load_users()

    def _load_users(self) -> Dict[str, Dict[str, Any]]:
        """Carrega usuários do arquivo JSON, garantindo que o admin sempre exista na memória."""
        users_data = {}
        try:
            if self.users_file.exists() and self.users_file.stat().st_size > 0:
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    loaded_data = json.load(f)

                for username, data in loaded_data.items():
                    username_lower = username.lower()
                    if isinstance(data, dict) and "password" in data:
                        permissions = data.get("permissions", ["run_analysis"])
                        users_data[username_lower] = {"password": data["password"], "permissions": permissions}
        except Exception as e:
            logging.error(f"Erro ao carregar o arquivo de usuários: {e}.")
            users_data = {}

        # Garante que o admin principal (do config) sempre exista na memória e tenha todas as permissões
        if self.admin_user in users_data:
            users_data[self.admin_user]['permissions'] = list(AVAILABLE_PERMISSIONS.keys())
        else:
            # Cria um admin FALSO na memória para a lógica de "primeiro acesso"
            users_data[self.admin_user] = {"password": "temp_placeholder", "permissions": list(AVAILABLE_PERMISSIONS.keys())}

        return dict(sorted(users_data.items()))

    def _save_users(self):
        """Salva o dicionário de usuários atual no arquivo JSON."""
        try:
            self.users_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.users_file, 'w', encoding='utf-8') as f:
                json.dump(self.users, f, indent=2, ensure_ascii=False)
            logging.info(f"Banco de dados de usuários salvo em: {self.users_file}")
        except Exception as e:
            logging.error(f"Falha ao salvar o banco de dados de usuários: {e}")

    def save_user(self, username: str, password: Optional[str], permissions: List[str]):
        """Adiciona um novo usuário ou atualiza um existente."""
        username_lower = username.lower()
        user_data = self.users.get(username_lower)

        if password: # Se uma nova senha foi fornecida, faz o hash
            hashed_pw = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        elif user_data: # Se está editando e não forneceu senha, mantém a antiga
            hashed_pw = user_data['password']
        else: # Se é um usuário novo, a senha é obrigatória
            raise ValueError("A senha é obrigatória para novos usuários.")

        # O admin principal sempre tem todas as permissões
        if username_lower == self.admin_user:
            permissions = list(AVAILABLE_PERMISSIONS.keys())
        # Garante que outros usuários tenham pelo menos a permissão básica
        elif "run_analysis" not in permissions:
             permissions.append("run_analysis")

        self.users[username_lower] = {
            "password": hashed_pw,
            "permissions": sorted(list(set(permissions)))
        }
        self._save_users()

    def delete_user(self, username: str):
        """Remove um usuário do banco de dados."""
        username_lower = username.lower()
        if username_lower == self.admin_user:
            logging.warning("Tentativa de excluir o usuário administrador principal.")
            raise ValueError("O administrador principal não pode ser excluído.")

        if username_lower in self.users:
            del self.users[username_lower]
            self._save_users()
            logging.info(f"Usuário '{username_lower}' excluído.")

    def authenticate(self, username: str, password: str) -> Tuple[bool, Optional[str], List[str]]:
        """Verifica as credenciais do usuário."""
        username_lower = username.lower()
        user_data = self.users.get(username_lower)

        if user_data and password == "": # Usado para pegar permissões sem logar
             return True, username, user_data.get("permissions", [])

        if user_data and user_data["password"] != "temp_placeholder":
            hashed_pw = user_data["password"].encode('utf-8')
            if bcrypt.checkpw(password.encode('utf-8'), hashed_pw):
                permissions = user_data.get("permissions", [])
                return True, username, permissions

        return False, None, []

    def reload_users(self):
        """Recarrega a lista de usuários do arquivo JSON."""
        self.users = self._load_users()