from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from bs4 import BeautifulSoup
import base64
import re
from io import BytesIO
from urllib.parse import urljoin
from urllib.parse import urljoin, urlparse

app = Flask(__name__)
CORS(app)  # Permitir requisições do frontend

@app.route('/api/get-captcha', methods=['POST'])
def get_captcha():
    try:
        data = request.json
        url = data.get('url')
        
        if not url:
            return jsonify({'error': 'URL não fornecida'}), 400
        
        # Criar sessão para manter cookies
        session = requests.Session()
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        session.headers.update(headers)
        
        # Fazer requisição para a página da NFC-e
        response = session.get(url, timeout=10)
        response.raise_for_status()
        
        # Parse do HTML
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Estratégias múltiplas para encontrar o captcha
        captcha_img = None
        captcha_base64 = None
        captcha_url = None
        
        # Estratégia 1: Buscar imagem com data:image (base64) - caso da SEFIN
        for img in soup.find_all('img'):
            src = img.get('src', '')
            if src and src.startswith('data:image'):
                # Extrair base64 diretamente
                if 'base64,' in src:
                    captcha_base64 = src.split('base64,')[1]
                    captcha_img = img
                    captcha_url = src  # Guardar URL completa para referência
                    break
        
        # Estratégia 2: Buscar por ID comum
        if not captcha_img:
            captcha_img = soup.find('img', {'id': re.compile(r'captcha|imgcaptcha', re.I)})
        
        # Estratégia 3: Buscar por src contendo captcha
        if not captcha_img:
            captcha_img = soup.find('img', src=re.compile(r'captcha|jcaptcha|simplecaptcha|kaptcha', re.I))
        
        # Estratégia 4: Buscar por class contendo captcha
        if not captcha_img:
            captcha_img = soup.find('img', class_=re.compile(r'captcha', re.I))
        
        # Estratégia 5: Buscar por alt contendo captcha
        if not captcha_img:
            captcha_img = soup.find('img', alt=re.compile(r'captcha', re.I))
        
        # Estratégia 6: Buscar qualquer imagem dentro de um formulário próximo a input de texto
        if not captcha_img:
            form = soup.find('form')
            if form:
                # Buscar imagem dentro do formulário
                form_imgs = form.find_all('img')
                form_inputs = form.find_all('input', type='text')
                if form_imgs and form_inputs:
                    # Se há imagem e input no mesmo form, provavelmente é o captcha
                    captcha_img = form_imgs[0]
        
        # Estratégia 7: Buscar imagem próxima a input com name="sefin_response" (caso específico SEFIN)
        if not captcha_img:
            sefin_input = soup.find('input', {'name': 'sefin_response'})
            if sefin_input:
                parent = sefin_input.find_parent()
                if parent:
                    captcha_img = parent.find('img')
        
        # Estratégia 8: Buscar todas as imagens e verificar se alguma parece ser captcha
        if not captcha_img:
            all_imgs = soup.find_all('img')
            for img in all_imgs:
                src = img.get('src', '')
                # Imagens pequenas geralmente são captchas
                if any(keyword in src.lower() for keyword in ['captcha', 'code', 'image', 'verify']):
                    captcha_img = img
                    break
        
        # Estratégia 9: Buscar por padrão de URL comum de captcha
        if not captcha_img:
            for img in soup.find_all('img'):
                src = img.get('src', '')
                # URLs que podem ser captcha (geralmente têm parâmetros ou paths específicos)
                if re.search(r'(captcha|jcaptcha|kaptcha|simplecaptcha|verify)', src, re.I):
                    captcha_img = img
                    break
        
        # Estratégia 10: Buscar imagens pequenas (captchas geralmente são pequenos)
        if not captcha_img:
            for img in soup.find_all('img'):
                width = img.get('width', '')
                height = img.get('height', '')
                style = img.get('style', '')
                # Verificar dimensões no style também
                if 'width' in style.lower():
                    width_match = re.search(r'width\s*:\s*(\d+)', style, re.I)
                    if width_match:
                        width = width_match.group(1)
                # Captchas geralmente têm dimensões pequenas
                if width:
                    try:
                        w = int(width)
                        if 50 <= w <= 300:  # Dimensões típicas de captcha
                            captcha_img = img
                            break
                    except:
                        pass
        
        if not captcha_img:
            # Debug: retornar informações sobre as imagens encontradas
            all_imgs = soup.find_all('img')
            img_info = [{'src': img.get('src'), 'id': img.get('id'), 'alt': img.get('alt')} 
                       for img in all_imgs[:10]]  # Primeiras 10 imagens
            return jsonify({
                'error': 'Captcha não encontrado na página',
                'debug': {
                    'total_images': len(all_imgs),
                    'images_found': img_info,
                    'html_preview': response.text[:2000]  # Primeiros 2000 caracteres para debug
                }
            }), 404
        
        # Obter a imagem do captcha
        captcha_url = captcha_img.get('src', '')
        
        # Se já temos base64 (data:image), usar diretamente
        if captcha_base64:
            pass  # Já temos o base64
        elif captcha_url.startswith('data:image'):
            # Extrair base64 de data:image
            if 'base64,' in captcha_url:
                captcha_base64 = captcha_url.split('base64,')[1]
            else:
                return jsonify({'error': 'Formato de imagem base64 inválido'}), 500
        else:
            # É uma URL, precisa baixar
            captcha_url = captcha_url.strip()
            captcha_url = re.sub(r'\s+', '', captcha_url)
            
            # Construir URL completa se for relativa
            if captcha_url.startswith('//'):
                captcha_url = 'https:' + captcha_url
            elif captcha_url.startswith('/'):
                parsed = urlparse(url)
                captcha_url = f"{parsed.scheme}://{parsed.netloc}{captcha_url}"
            elif not captcha_url.startswith('http'):
                captcha_url = urljoin(url, captcha_url)
            
            # Baixar a imagem do captcha usando a mesma sessão
            captcha_response = session.get(captcha_url, timeout=10)
            captcha_response.raise_for_status()
            
            # Converter para base64
            captcha_base64 = base64.b64encode(captcha_response.content).decode('utf-8')
        
        # Encontrar o formulário para obter todos os dados necessários
        form = soup.find('form')
        form_data = {}
        csrf_token = None
        
        if form:
            # Coletar todos os campos hidden do formulário
            hidden_inputs = form.find_all('input', type='hidden')
            for input_field in hidden_inputs:
                name = input_field.get('name')
                value = input_field.get('value', '')
                if name:
                    form_data[name] = value
                    # Capturar CSRF token
                    if name == 'csrf_token' or 'csrf' in name.lower():
                        csrf_token = value
        
        # Encontrar o campo de input do captcha (SEFIN usa 'sefin_response')
        captcha_input = soup.find('input', {'name': 'sefin_response'}) or \
                       soup.find('input', {'name': re.compile(r'captcha', re.I)}) or \
                       soup.find('input', {'id': re.compile(r'captcha', re.I)})
        
        captcha_input_name = captcha_input.get('name') if captcha_input else 'sefin_response'
        
        # Encontrar a action do formulário
        form_action = form.get('action') if form else ''
        
        result = {
            'captcha_image': captcha_base64,
            'captcha_input_name': captcha_input_name,
            'session_cookies': dict(session.cookies),
            'form_data': form_data,  # Enviar todos os campos hidden
            'form_action': form_action  # Enviar a action do formulário
        }
        
        # Adicionar CSRF token se encontrado
        if csrf_token:
            result['csrf_token'] = csrf_token
        
        # Adicionar URL para debug se não for base64
        if captcha_url and not captcha_url.startswith('data:'):
            result['captcha_url'] = captcha_url
        
        return jsonify(result)
        
    except requests.exceptions.RequestException as e:
        return jsonify({'error': f'Erro ao acessar a URL: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'error': f'Erro ao processar: {str(e)}'}), 500

@app.route('/api/get-products', methods=['POST'])
def get_products():
    try:
        data = request.json
        url = data.get('url')
        captcha = data.get('captcha')
        session_cookies = data.get('session_cookies', {})  # Receber cookies da sessão anterior
        form_data_from_captcha = data.get('form_data', {})  # Receber dados do formulário da primeira requisição
        form_action_from_captcha = data.get('form_action', '')  # Receber action do formulário
        captcha_input_name = data.get('captcha_input_name', 'sefin_response')  # Nome do campo de captcha
        
        if not url or not captcha:
            return jsonify({'error': 'URL e captcha são obrigatórios'}), 400
        
        # Criar sessão e restaurar cookies da sessão anterior
        session = requests.Session()
        if session_cookies:
            # Atualizar cookies da sessão
            for name, value in session_cookies.items():
                session.cookies.set(name, value)
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        session.headers.update(headers)
        
        # Usar os dados do formulário da primeira requisição
        form_data = form_data_from_captcha.copy() if form_data_from_captcha else {}
        
        # Adicionar o captcha ao formulário
        form_data[captcha_input_name] = captcha
        
        # Construir URL de submissão
        if form_action_from_captcha:
            submit_url = urljoin(url, form_action_from_captcha)
        else:
            # Tentar encontrar a action fazendo uma requisição GET (fallback)
            get_response = session.get(url, timeout=10)
            get_response.raise_for_status()
            soup = BeautifulSoup(get_response.text, 'html.parser')
            form = soup.find('form')
            if form:
                form_action = form.get('action', '')
                if form_action:
                    submit_url = urljoin(url, form_action)
                else:
                    submit_url = url
            else:
                submit_url = url
        
        # Headers para POST
        post_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Referer': url,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
            'Origin': url.split('/consultanfce')[0] if '/consultanfce' in url else url.rsplit('/', 1)[0]
        }
        
        # Submeter o formulário usando a mesma sessão (mantém cookies)
        post_response = session.post(submit_url, data=form_data, headers=post_headers, timeout=10)
        post_response.raise_for_status()
        
        # Detectar encoding da resposta
        content = post_response.content
        if b'charset=windows-1252' in content or b'charset=Windows-1252' in content:
            try:
                html_text = content.decode('windows-1252')
            except:
                html_text = content.decode('utf-8', errors='ignore')
        elif b'charset=utf-8' in content or b'charset=UTF-8' in content:
            html_text = content.decode('utf-8')
        else:
            # Tentar detectar automaticamente
            try:
                html_text = content.decode('utf-8')
            except:
                try:
                    html_text = content.decode('windows-1252')
                except:
                    html_text = content.decode('latin-1', errors='ignore')
        
        # Parse da resposta para extrair produtos
        result_soup = BeautifulSoup(html_text, 'html.parser')
        
        products = []
        
        # Estratégia 1: Buscar tabela com id="tabResult" (estrutura específica da SEFIN)
        result_table = result_soup.find('table', {'id': 'tabResult'})
        
        # Debug: verificar se encontrou a tabela
        if not result_table:
            # Tentar buscar por qualquer tabela
            all_tables = result_soup.find_all('table')
            # Tentar buscar por id contendo "tabResult" ou "Result"
            for table in all_tables:
                table_id = table.get('id', '')
                if 'Result' in table_id or 'tab' in table_id.lower():
                    result_table = table
                    break
        
        if result_table:
            rows = result_table.find_all('tr')
            for row in rows:
                # Verificar se é uma linha de produto (tem id contendo "Item")
                row_id = row.get('id', '')
                # Aceitar IDs como "Item + 1", "Item+1", "Item 1", etc.
                if row_id and ('Item' in str(row_id) or 'item' in str(row_id).lower()):
                    # Extrair informações do produto
                    product = {}
                    
                    # Buscar todas as spans na linha para extrair dados
                    all_spans = row.find_all('span')
                    
                    for span in all_spans:
                        span_classes = span.get('class', [])
                        # Converter para lista se não for
                        if isinstance(span_classes, str):
                            span_classes = [span_classes]
                        elif not isinstance(span_classes, list):
                            span_classes = []
                        
                        span_text = span.get_text(strip=True)
                        span_class_str = ' '.join(span_classes)
                        
                        # Nome do produto (span class="txtTit")
                        if 'txtTit' in span_class_str and not product.get('name'):
                            product['name'] = span_text
                        
                        # Código do produto (span class="RCod")
                        elif 'RCod' in span_class_str:
                            # Extrair código entre parênteses: (Código: XXXXXX)
                            code_match = re.search(r'Código:\s*(\d+)', span_text)
                            if code_match:
                                product['code'] = code_match.group(1)
                        
                        # Quantidade (span class="Rqtd")
                        elif 'Rqtd' in span_class_str:
                            # Extrair número após "Qtde.:"
                            qtd_match = re.search(r'Qtde\.:\s*(\d+)', span_text)
                            if qtd_match:
                                product['quantity'] = qtd_match.group(1)
                        
                        # Unidade (span class="RUN")
                        elif 'RUN' in span_class_str:
                            # Extrair unidade após "UN:"
                            un_match = re.search(r'UN:\s*(\w+)', span_text)
                            if un_match:
                                product['unit'] = un_match.group(1)
                        
                        # Valor unitário (span class="RvlUnit")
                        elif 'RvlUnit' in span_class_str:
                            # Extrair valor após "Vl. Unit.:"
                            unit_value_match = re.search(r'Vl\.\s*Unit\.:\s*([\d,]+)', span_text)
                            if unit_value_match:
                                product['unit_value'] = unit_value_match.group(1).replace(',', '.')
                    
                    # Valor total (span class="valor") - pode estar em qualquer lugar da linha
                    total_value_span = row.find('span', class_='valor')
                    if total_value_span:
                        total_value_text = total_value_span.get_text(strip=True)
                        product['total_value'] = total_value_text.replace(',', '.')
                    
                    # Só adicionar se tiver pelo menos o nome
                    if product.get('name'):
                        products.append(product)
        
        # Estratégia 2: Buscar por linhas com id começando com "Item"
        if not products:
            item_rows = result_soup.find_all('tr', id=re.compile(r'^Item\s*\+', re.I))
            for row in item_rows:
                product = {}
                
                # Tentar extrair informações de forma genérica
                cells = row.find_all('td')
                if len(cells) >= 1:
                    # Primeira célula geralmente tem o nome e detalhes
                    first_cell = cells[0]
                    name_span = first_cell.find('span', class_=lambda x: x and 'txtTit' in x)
                    if name_span:
                        product['name'] = name_span.get_text(strip=True)
                    
                    # Extrair outros dados
                    for span in first_cell.find_all('span'):
                        span_class = span.get('class', [])
                        span_text = span.get_text(strip=True)
                        
                        # Verificar se a classe contém o nome esperado (pode ser lista ou string)
                        span_classes = span_class if isinstance(span_class, list) else [span_class] if span_class else []
                        span_class_str = ' '.join(span_classes) if span_classes else ''
                        
                        if 'RCod' in span_class_str:
                            code_match = re.search(r'Código:\s*(\d+)', span_text)
                            if code_match:
                                product['code'] = code_match.group(1)
                        elif 'Rqtd' in span_class_str:
                            qtd_match = re.search(r'Qtde\.:\s*(\d+)', span_text)
                            if qtd_match:
                                product['quantity'] = qtd_match.group(1)
                        elif 'RUN' in span_class_str:
                            un_match = re.search(r'UN:\s*(\w+)', span_text)
                            if un_match:
                                product['unit'] = un_match.group(1)
                        elif 'RvlUnit' in span_class_str:
                            unit_value_match = re.search(r'Vl\.\s*Unit\.:\s*([\d,]+)', span_text)
                            if unit_value_match:
                                product['unit_value'] = unit_value_match.group(1).replace(',', '.')
                    
                    # Valor total na segunda célula
                    if len(cells) >= 2:
                        valor_span = cells[1].find('span', class_='valor')
                        if valor_span:
                            product['total_value'] = valor_span.get_text(strip=True).replace(',', '.')
                    
                    if product.get('name'):
                        products.append(product)
        
        # Estratégia 3: Fallback genérico - buscar tabelas e extrair dados
        if not products:
            tables = result_soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    # Pular cabeçalhos
                    row_id = row.get('id', '')
                    if not row_id or 'Item' not in row_id:
                        continue
                    
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        # Tentar extrair nome da primeira célula
                        first_cell_text = cells[0].get_text(strip=True)
                        if first_cell_text and len(first_cell_text) > 5:
                            product = {
                                'name': first_cell_text.split('\n')[0] if '\n' in first_cell_text else first_cell_text,
                                'total_value': cells[1].get_text(strip=True) if len(cells) > 1 else ''
                            }
                            products.append(product)
        
        # Debug: informações sobre o que foi encontrado
        debug_info = {}
        if not products:
            all_tables = result_soup.find_all('table')
            debug_info['tables_found'] = len(all_tables)
            debug_info['table_ids'] = [t.get('id', 'no-id') for t in all_tables[:5]]
            
            tab_result = result_soup.find('table', {'id': 'tabResult'})
            debug_info['tabResult_found'] = tab_result is not None
            
            if tab_result:
                tab_rows = tab_result.find_all('tr')
                debug_info['tabResult_rows'] = len(tab_rows)
                debug_info['tabResult_row_ids'] = [r.get('id', 'no-id') for r in tab_rows[:5]]
            
            item_rows_found = result_soup.find_all('tr', id=re.compile(r'Item', re.I))
            debug_info['item_rows_found'] = len(item_rows_found)
            if item_rows_found:
                debug_info['first_row_id'] = item_rows_found[0].get('id')
                # Verificar spans na primeira linha
                first_row_spans = item_rows_found[0].find_all('span')
                debug_info['first_row_spans'] = len(first_row_spans)
                debug_info['first_row_span_classes'] = [s.get('class', []) for s in first_row_spans[:5]]
        
        # Retornar HTML completo para debug
        html_full = html_text if not products else None
        
        return jsonify({
            'products': products,
            'debug': debug_info if not products else None,
            'html_preview': html_text if not products else None,  # HTML completo para debug quando não há produtos
            'html_length': len(html_text) if html_text else 0
        })
        
    except requests.exceptions.RequestException as e:
        return jsonify({'error': f'Erro ao consultar NFC-e: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'error': f'Erro ao processar: {str(e)}'}), 500

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(debug=True, port=5000)

