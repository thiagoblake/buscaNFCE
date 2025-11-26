# Consulta NFC-e - Scanner QR Code

Sistema para escanear QR codes de NFC-e e consultar produtos sem precisar acessar o site da SEFIN diretamente.

## Funcionalidades

- 📱 Scanner de QR Code usando a câmera do dispositivo
- 🔐 Extração automática do captcha da página da SEFIN
- 📦 Listagem de produtos da NFC-e
- 🎨 Interface moderna e responsiva

## Requisitos

- Python 3.7 ou superior
- Navegador moderno com suporte a câmera (Chrome, Firefox, Edge)

## Instalação

1. Instale as dependências Python:

```bash
pip install -r requirements.txt
```

## Como Usar

1. Inicie o servidor backend:

```bash
python app.py
```

2. Abra o arquivo `index.html` no seu navegador ou use um servidor HTTP local:

```bash
# Usando Python
python -m http.server 8000

# Ou usando Node.js
npx http-server
```

3. Acesse `http://localhost:8000` no navegador

4. Clique em "Iniciar Scanner" e posicione o QR Code da NFC-e na frente da câmera

5. Ou cole manualmente a URL da NFC-e no campo de texto

6. Preencha o captcha exibido na tela

7. Clique em "Consultar NFC-e" para ver os produtos

## Estrutura do Projeto

- `index.html` - Interface frontend com scanner de QR code
- `app.py` - Backend Flask para scraping da SEFIN
- `requirements.txt` - Dependências Python

## Notas

- O sistema faz scraping do site da SEFIN de Rondônia
- É necessário preencher o captcha corretamente para obter os produtos
- O backend roda na porta 5000 por padrão

