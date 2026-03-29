# Organizador MultiDrive Pro

Um utilitário Python/PySide6 para organizar arquivos duplicados e comparar o conteúdo do seu computador com serviços de nuvem como **Google Drive** e **OneDrive**.

🔗 [Acesse a Landing Page do Projeto](https://helde.github.io/organizador_multidrive/)

## Características
* Scanner local de alto desempenho (usando MD5 nativo).
* Integração com as APIs Oficiais do Google Drive (OAuth) e Microsoft OneDrive (MSAL).
* Interface limpa, premium e unificada para controle sobre quais arquivos **Manter, Mover ou Apagar** no ambiente local.
* Tabela de exibição com as diferenças precisas de onde seus arquivos estão.

## Requisitos

- Python 3.10+
- Bibliotecas descritas no `requirements.txt`.

### Instalação

Clone o repositório e instale as dependências:
```bash
git clone https://github.com/helde/organizador_multidrive.git
cd organizador_multidrive
pip install -r requirements.txt
```

### Configurando o Google Drive API
1. Acesse o [Google Cloud Console](https://console.cloud.google.com/).
2. Crie um projeto e ative a **Google Drive API**.
3. Vá em Credenciais, e crie credenciais do tipo "Client ID (Desktop)".
4. Baixe o arquivo JSON gerado, renomeie para `credentials.json` e coloque na pasta raiz.
5. Na primeira execução, será gerado o arquivo `token_gdrive.json` após você permitir o login pelo navegador.

### Rodando o App
Dentro da pasta do projeto:
```bash
python -m app
```

## Como Contribuir
Crie um *fork* deste repositório, faça as alterações necessárias numa *branch* separada e abra um *Pull Request*. Sugestões visuais para a Landing Page na pasta `docs/` também são muito bem-vindas!

## Licença
Distribuído sob a licença MIT. Veja `LICENSE` para mais detalhes.
