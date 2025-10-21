import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

class ConfigLoader:
    """
    Carrega e fornece acesso seguro às configurações do 'config.json'.
    Usa pathlib para gerenciamento moderno de caminhos.
    """

    def __init__(self, config_filename: str = "config.json") -> None:
        """
        Carrega o arquivo de configuração.

        Args:
            config_filename: O nome do arquivo de configuração.

        Raises:
            FileNotFoundError: Se o config.json não for encontrado.
            json.JSONDecodeError: Se o config.json tiver um formato inválido.
        """
        if getattr(sys, 'frozen', False):
            self.base_path: Path = Path(sys.executable).parent
        else:
            self.base_path: Path = Path(__file__).parent.parent.parent

        self.config_path: Path = self.base_path / config_filename

        if not self.config_path.exists():
            raise FileNotFoundError(f"Arquivo de configuração não encontrado em: {self.config_path}")

        with open(self.config_path, 'r', encoding='utf-8') as f:
            self._config_data: Dict[str, Any] = json.load(f)

    @property
    def salt(self) -> str:
        return self._config_data.get("SECURITY", {}).get("SALT", "default_salt_if_not_found")

    @property
    def admin_user(self) -> str:
        return self._config_data.get("SECURITY", {}).get("ADMIN_USER", "admin")

    @property
    def tolerancia_valor(self) -> float:
        return self._config_data.get("FISCAL_RULES", {}).get("TOLERANCIA_VALOR", 0.03)

    @property
    def cfop_sem_credito_icms(self) -> List[str]:
        return self._config_data.get("FISCAL_RULES", {}).get("CFOP_SEM_CREDITO_ICMS", [])

    @property
    def cfop_sem_credito_ipi(self) -> List[str]:
        return self._config_data.get("FISCAL_RULES", {}).get("CFOP_SEM_CREDITO_IPI", [])

    @property
    def theme_name(self) -> str:
        return self._config_data.get("UI_THEME", {}).get("THEME_NAME", "SuperModerno")

    @property
    def font_family(self) -> str:
        return self._config_data.get("UI_THEME", {}).get("FONT_FAMILY", "Segoe UI")

    @property
    def theme_definition(self) -> Dict[str, Any]:
        return self._config_data.get("UI_THEME", {}).get("THEME_DEFINITION", {})

    @property
    def btn_colors(self) -> Dict[str, Any]:
        return self._config_data.get("UI_THEME", {}).get("BTN_COLORS", {})

    @property
    def db_path(self) -> Path:
        """Retorna o caminho completo para o banco de dados de usuários."""
        return self.base_path / 'database_usuarios.json'

    @property
    def icons_path(self) -> Path:
        """Retorna o caminho completo para a pasta de ícones."""
        return self.base_path / 'icons'

    @property
    def app_icon_name(self) -> str:
        return self._config_data.get("UI_THEME", {}).get("APP_ICON_NAME", "")

    @property
    def app_icon_path(self) -> Optional[Path]:
        """Retorna o caminho completo para o ícone da aplicação, ou None se não for definido."""
        icon_name = self.app_icon_name
        if not icon_name:
            return None

        icon_path = self.icons_path / icon_name
        if icon_path.exists():
            return icon_path

        return None
