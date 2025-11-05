#!/usr/bin/env python3
"""
Flask сервер для управления прогрессом изучения дисциплин
Работает с JSON файлом вместо Markdown для более удобной программной обработки
Конфигурация через config.json для настройки групп и автогенерации уроков
"""

from flask import Flask, send_file, jsonify, request, redirect
from flask_cors import CORS
import os
import json
import re
from datetime import datetime
import markdown
from pathlib import Path

app = Flask(__name__, static_folder='static', static_url_path='/static')
CORS(app)  # Разрешаем CORS для работы с HTML

# Путь к папке education
EDUCATION_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_JSON = os.path.join(EDUCATION_DIR, 'config.json')
PROGRESS_DIR = os.path.join(EDUCATION_DIR, 'progress')
PROGRESS_MD = os.path.join(PROGRESS_DIR, 'progress.md')
REPORTS_DIR = os.path.join(EDUCATION_DIR, 'reports')

# Создаём директорию для отчетов если её нет
if not os.path.exists(REPORTS_DIR):
    os.makedirs(REPORTS_DIR)

def load_config():
    """Загружает конфигурацию из config.json"""
    try:
        with open(CONFIG_JSON, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Файл {CONFIG_JSON} не найден")
        return None
    except Exception as e:
        print(f"ERROR: Ошибка чтения config.json: {e}")
        return None

def discover_topics(discipline_id):
    """Автоматически находит все уроки в папке дисциплины"""
    config = load_config()
    if not config:
        return []
    
    # Находим дисциплину в конфигурации
    discipline = None
    for disc in config.get('disciplines', []):
        if disc['id'] == discipline_id:
            discipline = disc
            break
    
    if not discipline:
        return []
    
    # Получаем основную папку дисциплины и паттерн
    directory = discipline.get('directory', discipline_id)
    pattern = discipline.get('topics', {}).get('pattern', r'\d{2}_\w+\.md$')

    # Дополнительные директории (если указаны в конфигурации)
    extra_directories = discipline.get('topics', {}).get('extra_directories', [])

    # Формируем список уникальных директорий для поиска материалов
    directories_to_scan = []
    seen_directories = set()

    for dir_name in [directory] + extra_directories:
        if not dir_name or dir_name in seen_directories:
            continue
        full_path = os.path.join(EDUCATION_DIR, dir_name)
        if os.path.exists(full_path):
            directories_to_scan.append((dir_name, Path(full_path)))
            seen_directories.add(dir_name)

    if not directories_to_scan:
        return []

    topics = []
    seen_files = set()

    # Ищем все markdown файлы в перечисленных папках дисциплины
    for dir_name, path_obj in directories_to_scan:
        for file_path in path_obj.glob('*.md'):
            filename = file_path.name
            if not re.match(pattern, filename):
                continue

            file_key = (dir_name, filename)
            if file_key in seen_files:
                continue

            match = re.match(r'(\d{2})_(.+)\.md$', filename)
            if not match:
                continue

            topic_id = int(match.group(1))
            topic_name = match.group(2).replace('_', ' ').title()

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    first_line = f.readline().strip()
                    if first_line.startswith('# '):
                        topic_name = first_line[2:].strip()
            except Exception:
                pass

            topics.append({
                'id': topic_id,
                'name': topic_name,
                'file': filename,
                'directory': dir_name
            })

            seen_files.add(file_key)
    
    # Сортируем по ID
    topics.sort(key=lambda x: x['id'])
    
    # Обновляем ID если нужно (переназначаем от 1)
    for idx, topic in enumerate(topics, start=1):
        topic['id'] = idx
    
    return topics

def get_groups_config(discipline_id):
    """Получает список групп для конкретной дисциплины"""
    config = load_config()
    if not config:
        return []
    
    # Находим дисциплину
    for disc in config.get('disciplines', []):
        if disc['id'] == discipline_id:
            return disc.get('groups', {}).get('all_groups', [])
    
    return []

def get_filter_categories(discipline_id):
    """Получает категории групп для фильтрации конкретной дисциплины"""
    config = load_config()
    if not config:
        return []
    
    # Находим дисциплину
    for disc in config.get('disciplines', []):
        if disc['id'] == discipline_id:
            return disc.get('groups', {}).get('categories', [])
    
    return []

def get_discipline_config(discipline_id):
    """Получает конфигурацию дисциплины"""
    config = load_config()
    if not config:
        return None
    
    for disc in config.get('disciplines', []):
        if disc['id'] == discipline_id:
            return disc
    
    return None

def get_all_disciplines():
    """Получает список всех дисциплин"""
    config = load_config()
    if not config:
        return []
    
    return config.get('disciplines', [])

def load_progress(discipline_id='cpp'):
    """Загружает данные прогресса из JSON файла и объединяет с конфигурацией"""
    try:
        # Путь к файлу прогресса дисциплины
        progress_file = os.path.join(PROGRESS_DIR, f'{discipline_id}_progress.json')
        
        # Загружаем данные прогресса
        progress_data = {}
        try:
            with open(progress_file, 'r', encoding='utf-8') as f:
                disc_data = json.load(f)
                progress_data = disc_data.get('progress', {})
        except:
            pass
        
        # Получаем актуальные темы из конфигурации
        topics = discover_topics(discipline_id)
        groups = get_groups_config(discipline_id)
        categories = get_filter_categories(discipline_id)
        discipline_config = get_discipline_config(discipline_id)
        
        # Создаем новую структуру данных
        data = {
            'discipline_id': discipline_id,
            'discipline_name': discipline_config.get('name', 'Дисциплина') if discipline_config else 'Дисциплина',
            'metadata': {
                'title': f"Прогресс изучения {discipline_config.get('name', 'Дисциплины')} по группам",
                'last_update': datetime.now().strftime('%d.%m.%Y, %H:%M:%S'),
                'version': '3.0'
            },
            'status_definitions': {
                '1': {'symbol': '✅', 'name': 'Тема пройдена и закреплена', 'description': 'Пройдена'},
                '2': {'symbol': '🔄', 'name': 'Тема в процессе изучения', 'description': 'В процессе'},
                '3': {'symbol': '⏳', 'name': 'Тема запланирована', 'description': 'Запланирована'},
                '4': {'symbol': '❌', 'name': 'Тема пропущена / требует повторения', 'description': 'Пропущена'}
            },
            'topics': topics,
            'groups': groups,
            'filter_categories': categories,
            'progress': progress_data
        }
        
        return data
    except Exception as e:
        print(f"ERROR: Ошибка загрузки данных: {e}")
        return None



def generate_discipline_report(discipline_id='cpp'):
    """Генерирует полноценный отчет по дисциплине для анализа"""
    data = load_progress(discipline_id)
    if not data:
        return False
    
    # Получаем конфигурацию для дат и преподавателя
    config = load_config()
    teacher = config.get('metadata', {}).get('teacher', 'Не указан')
    
    # Находим дисциплину в конфиге
    discipline_config = None
    for disc in config.get('disciplines', []):
        if disc['id'] == discipline_id:
            discipline_config = disc
            break
    
    date_start = discipline_config.get('date_start', 'Не указана') if discipline_config else 'Не указана'
    date_end = discipline_config.get('date_end', 'Не указана') if discipline_config else 'Не указана'
    
    try:
        # Рассчитываем статистику для отчета
        topics_count = len(data['topics'])
        groups_count = len(data['groups'])
        total_items = topics_count * groups_count
        
        # Собираем статистику
        stats = {
            'completed': 0,
            'in_progress': 0,
            'planned': 0,
            'skipped': 0,
            'groups_stats': {}
        }
        
        for topic in data['topics']:
            topic_id = str(topic['id'])
            for group in data['groups']:
                status = data['progress'].get(topic_id, {}).get(group, 3)
                if status == 1:
                    stats['completed'] += 1
                elif status == 2:
                    stats['in_progress'] += 1
                elif status == 4:
                    stats['skipped'] += 1
                else:
                    stats['planned'] += 1
                
                # Статистика по группам
                if group not in stats['groups_stats']:
                    stats['groups_stats'][group] = {'completed': 0, 'in_progress': 0, 'planned': 0, 'skipped': 0}
                # Исправление: корректное индексирование для статуса
                status_key = ['planned', 'completed', 'in_progress', 'skipped'][status - 1] if status in [1, 2, 3, 4] else 'planned'
                stats['groups_stats'][group][status_key] += 1
        
        # Формируем Markdown отчет
        md_lines = [
            f"# Отчет по дисциплине: {data['discipline_name']}",
            "",
            f"**Преподаватель:** {teacher}  ",
            f"**Дата начала:** {date_start if date_start else 'Не указана'}  ",
            f"**Дата окончания:** {date_end if date_end else 'Не указана'}  ",
            "",
            f"**Дата генерации отчета:** {datetime.now().strftime('%d.%m.%Y, %H:%M:%S')}  ",
            f"**Версия данных:** {data['metadata'].get('last_update', 'Не указано')}  ",
            "",
            "---",
            "",
            "## Общая статистика",
            "",
            f"- **Всего тем:** {topics_count}",
            f"- **Всего групп:** {groups_count}",
            f"- **Всего записей прогресса:** {total_items}",
            "",
            "### Статусы изучения",
            "",
            f"- ✅ **Пройдено:** {stats['completed']} ({(stats['completed']/total_items*100 if total_items > 0 else 0):.1f}%)",
            f"- 🔄 **В процессе:** {stats['in_progress']} ({(stats['in_progress']/total_items*100 if total_items > 0 else 0):.1f}%)",
            f"- ⏳ **Запланировано:** {stats['planned']} ({(stats['planned']/total_items*100 if total_items > 0 else 0):.1f}%)",
            f"- ❌ **Пропущено:** {stats['skipped']} ({(stats['skipped']/total_items*100 if total_items > 0 else 0):.1f}%)",
            "",
            "---",
            "",
            "## Обозначения статусов"
        ]
        
        # Добавляем определения статусов
        for status_id, status_info in sorted(data['status_definitions'].items()):
            md_lines.append(f"- {status_info['symbol']} - {status_info['name']}")
        
        md_lines.extend(["", "---", "", "## Прогресс групп", ""])
        
        # Заголовок таблицы
        groups = data['groups']
        table_header = f"| Тема | {' | '.join(groups)} |"
        table_separator = f"|------|{'|'.join(['---' for _ in groups])}|"
        md_lines.extend([table_header, table_separator])
        
        # Строки таблицы
        for topic in data['topics']:
            topic_id = str(topic['id'])
            if topic_id in data['progress']:
                status_symbols = []
                for group in groups:
                    status_id = data['progress'][topic_id].get(group, 3)
                    symbol = data['status_definitions'][str(status_id)]['symbol']
                    status_symbols.append(symbol)
                row = f"| {topic['id']}. {topic['name']} | {' | '.join(status_symbols)} |"
                md_lines.append(row)
        
        # Итоговая строка с процентами
        percent_row = ["**Общий прогресс**"]
        for group in groups:
            completed = sum(1 for topic in data['topics'] 
                          if data['progress'].get(str(topic['id']), {}).get(group, 3) == 1)
            percent = int(completed / topics_count * 100) if topics_count > 0 else 0
            percent_row.append(f"**{percent}%**")
        md_lines.append(f"| {' | '.join(percent_row)} |")
        
        md_lines.extend(["", "---", ""])
        
        # Общая статистика
        md_lines.extend([
            "## Общая статистика",
            "",
            "### По темам (сколько групп прошли)",
            "| Тема | Пройдено | В процессе | Запланировано |",
            "|------|----------|------------|---------------|"
        ])
        
        for topic in data['topics']:
            topic_id = str(topic['id'])
            completed = 0
            in_progress = 0
            planned = 0
            
            if topic_id in data['progress']:
                for group in groups:
                    status_id = data['progress'][topic_id].get(group, 3)
                    if status_id == 1:
                        completed += 1
                    elif status_id == 2:
                        in_progress += 1
                    else:
                        planned += 1
            
            short_name = topic['name'][:50] + '...' if len(topic['name']) > 50 else topic['name']
            md_lines.append(f"| {topic['id']}. {short_name} | {completed} | {in_progress} | {planned} |")
        
        # Детальная статистика по группам
        md_lines.extend([
            "",
            "### Детальная статистика по группам",
            "",
            "| Группа | Завершено | В процессе | Запланировано | Пропущено | Процент завершения |",
            "|--------|-----------|------------|---------------|-----------|-------------------|"
        ])
        
        for group in groups:
            if group in stats['groups_stats']:
                g_stats = stats['groups_stats'][group]
                completed = g_stats['completed']
                total_group = completed + g_stats['in_progress'] + g_stats['planned'] + g_stats['skipped']
                percent = (completed / topics_count * 100) if topics_count > 0 else 0
                md_lines.append(f"| {group} | {completed} | {g_stats['in_progress']} | {g_stats['planned']} | {g_stats['skipped']} | {percent:.1f}% |")
        
        md_lines.extend([
            "",
            "---",
            "",
            "## Быстрая навигация по темам",
            ""
        ])
        
        for topic in data['topics']:
            # Используем directory из topic если есть
            dir_path = topic.get('directory', discipline_id) if 'directory' in topic else discipline_id
            md_lines.append(f"- [{topic['id']}. {topic['name']}](/lesson/{dir_path}/{topic['file']})")
        
        md_lines.extend([
            "",
            "---",
            "",
            f"**Данные актуальны на:** {data['metadata'].get('last_update', 'Не указано')}",
            ""
        ])
        
        # Возвращаем текст отчета (не сохраняем в файл)
        return '\n'.join(md_lines)
    except Exception as e:
        print(f"ERROR: Ошибка генерации Markdown: {e}")
    return False

@app.route('/api/disciplines')
def get_disciplines_list():
    """API: получить список всех дисциплин с подсчетом тем и групп"""
    try:
        config = load_config()
        if config:
            disciplines = config.get('disciplines', [])
            # Добавляем краткую информацию о каждой дисциплине включая курс и семестр
            result = []
            for disc in disciplines:
                # Подсчитываем количество тем/лекций для дисциплины
                topics = discover_topics(disc['id'])
                topics_count = len(topics)
                
                result.append({
                    'id': disc['id'],
                    'name': disc['name'],
                    'description': disc.get('description', ''),
                    'directory': disc.get('directory', disc['id']),
                    'course': disc.get('course', 1),  # По умолчанию 1 курс
                    'semester': disc.get('semester', 'fall'),  # По умолчанию осень
                    'groups': disc.get('groups', {}),  # Информация о группах для подсчета в админке
                    'topics_count': topics_count,  # Количество найденных тем/лекций (факт)
                    'planned_topics_count': disc.get('planned_topics_count', 0)  # Планируемое количество тем
                })
            return jsonify(result)
        return jsonify([])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/discipline/<discipline_id>/full')
def get_discipline_full(discipline_id):
    """API: получить полную информацию о дисциплине"""
    try:
        data = load_progress(discipline_id)
        if data:
            return jsonify(data)
        return jsonify({'error': f'Дисциплина {discipline_id} не найдена'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Алиасы с множественным числом для удобства (редирект на каноничные endpoints)
@app.route('/api/disciplines/<discipline_id>/full')
def get_discipline_full_alias(discipline_id):
    # 308 сохраняет метод/тело запроса
    return redirect(f'/api/discipline/{discipline_id}/full', code=308)

@app.route('/api/discipline/<discipline_id>/progress')
def get_discipline_progress(discipline_id):
    """API: получить только данные прогресса дисциплины"""
    try:
        data = load_progress(discipline_id)
        if data and 'progress' in data:
            return jsonify(data['progress'])
        return jsonify({})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/disciplines/<discipline_id>/progress')
def get_discipline_progress_alias(discipline_id):
    return redirect(f'/api/discipline/{discipline_id}/progress', code=308)

@app.route('/api/discipline/<discipline_id>/progress', methods=['POST'])
def update_discipline_progress(discipline_id):
    """API: обновить данные прогресса дисциплины"""
    try:
        progress_data = request.json
        
        # Разрешаем пустой объект {} для инициализации
        if progress_data is None:
            print(f"ERROR: progress_data is None for {discipline_id}")
            return jsonify({'error': 'Данные не переданы'}), 400
        
        # Сохраняем прогресс
        progress_file = os.path.join(PROGRESS_DIR, f'{discipline_id}_progress.json')
        
        disc_config = get_discipline_config(discipline_id)
        discipline_name = disc_config.get('name', 'Дисциплина') if disc_config else 'Дисциплина'
        
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump({
                'discipline_id': discipline_id,
                'discipline_name': discipline_name,
                'last_update': datetime.now().strftime('%d.%m.%Y, %H:%M:%S'),
                'progress': progress_data
            }, f, ensure_ascii=False, indent=2)
        
        return jsonify({'success': True, 'message': f'Данные сохранены для дисциплины {discipline_id}'})
    except Exception as e:
        print(f"ERROR saving progress for {discipline_id}: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/discipline/<discipline_id>/report', methods=['POST'])
def generate_discipline_report_api(discipline_id):
    """API: сгенерировать отчет по дисциплине и сохранить в файл"""
    try:
        report = generate_discipline_report(discipline_id)
        if report:
            # Формируем имя файла с временной меткой
            timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            filename = f"{discipline_id}_report_{timestamp}.md"
            filepath = os.path.join(REPORTS_DIR, filename)
            
            # Сохраняем отчет в файл
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(report)
            
            return jsonify({
                'success': True, 
                'message': 'Отчет создан и сохранен',
                'filename': filename,
                'timestamp': timestamp
            })
        return jsonify({'error': f'Не удалось сгенерировать отчет для дисциплины {discipline_id}'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/disciplines/<discipline_id>/report', methods=['POST'])
def generate_discipline_report_api_alias(discipline_id):
    return redirect(f'/api/discipline/{discipline_id}/report', code=308)

@app.route('/api/reports')
def get_reports_list():
    """API: получить список всех отчетов"""
    try:
        if not os.path.exists(REPORTS_DIR):
            return jsonify([])
        
        reports = []
        for filename in os.listdir(REPORTS_DIR):
            if filename.endswith('.md'):
                filepath = os.path.join(REPORTS_DIR, filename)
                stat = os.stat(filepath)
                
                # Парсим имя файла: discipline_report_timestamp.md
                parts = filename.replace('.md', '').split('_report_')
                discipline_id = parts[0] if len(parts) > 0 else 'unknown'
                timestamp_str = parts[1] if len(parts) > 1 else ''
                
                # Получаем название дисциплины
                discipline_name = discipline_id
                disc_config = get_discipline_config(discipline_id)
                if disc_config:
                    discipline_name = disc_config.get('name', discipline_id)
                
                reports.append({
                    'filename': filename,
                    'discipline_id': discipline_id,
                    'discipline_name': discipline_name,
                    'timestamp': timestamp_str,
                    'size': stat.st_size,
                    'created': datetime.fromtimestamp(stat.st_ctime).strftime('%Y-%m-%d %H:%M:%S')
                })
        
        # Сортируем по времени создания (новые первые)
        reports.sort(key=lambda x: x['created'], reverse=True)
        return jsonify(reports)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/<filename>')
def get_report(filename):
    """API: получить содержимое отчета"""
    try:
        # Защита от path traversal
        if '..' in filename or '/' in filename or '\\' in filename:
            return jsonify({'error': 'Недопустимое имя файла'}), 400
        
        filepath = os.path.join(REPORTS_DIR, filename)
        if not os.path.exists(filepath):
            return jsonify({'error': 'Отчет не найден'}), 404
        
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        return jsonify({'success': True, 'content': content, 'filename': filename})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/<filename>', methods=['DELETE'])
def delete_report(filename):
    """API: удалить отчет"""
    try:
        # Защита от path traversal
        if '..' in filename or '/' in filename or '\\' in filename:
            return jsonify({'error': 'Недопустимое имя файла'}), 400
        
        filepath = os.path.join(REPORTS_DIR, filename)
        if not os.path.exists(filepath):
            return jsonify({'error': 'Отчет не найден'}), 404
        
        os.remove(filepath)
        return jsonify({'success': True, 'message': 'Отчет удален'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== ADMIN API ====================

def validate_discipline_data(data, creating=True):
    """
    Валидация данных дисциплины
    Возвращает (is_valid, error_message)
    """
    # Проверка обязательных полей
    required_fields = ['id', 'name', 'directory']
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f'Отсутствует обязательное поле: {field}'
    
    # Проверка формата ID (только латиница, цифры и подчеркивания)
    import re
    if not re.match(r'^[a-zA-Z0-9_]+$', data['id']):
        return False, 'ID должен содержать только латинские буквы, цифры и подчеркивания'
    
    # Проверка курса
    if 'course' in data:
        course = data['course']
        if not isinstance(course, int) or course < 1 or course > 4:
            return False, 'Курс должен быть числом от 1 до 4'
    
    # Проверка семестра
    if 'semester' in data:
        if data['semester'] not in ['fall', 'spring']:
            return False, 'Семестр должен быть "fall" или "spring"'
    
    # Проверка структуры групп
    if 'groups' in data:
        groups_data = data['groups']
        if not isinstance(groups_data, dict):
            return False, 'Поле "groups" должно быть объектом'
        
        if 'categories' in groups_data:
            if not isinstance(groups_data['categories'], list):
                return False, 'Поле "categories" должно быть массивом'
            
            for cat in groups_data['categories']:
                if not isinstance(cat, dict):
                    return False, 'Каждая категория должна быть объектом'
                if 'id' not in cat or 'name' not in cat:
                    return False, 'Каждая категория должна иметь "id" и "name"'
        
        if 'all_groups' in groups_data:
            if not isinstance(groups_data['all_groups'], list):
                return False, 'Поле "all_groups" должно быть массивом'
    
    return True, None

@app.route('/api/admin/disciplines', methods=['POST'])
def create_discipline():
    """API: создать новую дисциплину"""
    try:
        new_discipline = request.json
        if not new_discipline:
            return jsonify({'error': 'Данные не переданы'}), 400
        
        # Валидация данных
        is_valid, error_msg = validate_discipline_data(new_discipline, creating=True)
        if not is_valid:
            return jsonify({'error': error_msg}), 400
        
        # Загружаем текущую конфигурацию
        config = load_config()
        if not config:
            return jsonify({'error': 'Не удалось загрузить конфигурацию'}), 500
        
        # Проверяем, что дисциплина с таким ID не существует
        for disc in config.get('disciplines', []):
            if disc['id'] == new_discipline['id']:
                return jsonify({'error': f'Дисциплина с ID "{new_discipline["id"]}" уже существует'}), 400
        
        # Добавляем дисциплину
        config['disciplines'].append(new_discipline)
        
        # Сохраняем конфигурацию с отступами для читаемости
        with open(CONFIG_JSON, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        return jsonify({'success': True, 'message': 'Дисциплина создана', 'discipline': new_discipline})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/disciplines/<discipline_id>', methods=['PUT'])
def update_discipline(discipline_id):
    """API: обновить существующую дисциплину"""
    try:
        updated_data = request.json
        if not updated_data:
            return jsonify({'error': 'Данные не переданы'}), 400
        
        # Валидация данных
        is_valid, error_msg = validate_discipline_data(updated_data, creating=False)
        if not is_valid:
            return jsonify({'error': error_msg}), 400
        
        # Загружаем текущую конфигурацию
        config = load_config()
        if not config:
            return jsonify({'error': 'Не удалось загрузить конфигурацию'}), 500
        
        # Находим дисциплину
        discipline_found = False
        for idx, disc in enumerate(config['disciplines']):
            if disc['id'] == discipline_id:
                # Обновляем данные дисциплины
                config['disciplines'][idx] = updated_data
                discipline_found = True
                break
        
        if not discipline_found:
            return jsonify({'error': f'Дисциплина с ID "{discipline_id}" не найдена'}), 404
        
        # Сохраняем конфигурацию с отступами для читаемости
        with open(CONFIG_JSON, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        return jsonify({'success': True, 'message': 'Дисциплина обновлена', 'discipline': updated_data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/disciplines/<discipline_id>', methods=['DELETE'])
def delete_discipline(discipline_id):
    """API: удалить дисциплину"""
    try:
        # Загружаем текущую конфигурацию
        config = load_config()
        if not config:
            return jsonify({'error': 'Не удалось загрузить конфигурацию'}), 500
        
        # Находим и удаляем дисциплину
        initial_count = len(config['disciplines'])
        config['disciplines'] = [d for d in config['disciplines'] if d['id'] != discipline_id]
        
        if len(config['disciplines']) == initial_count:
            return jsonify({'error': f'Дисциплина с ID "{discipline_id}" не найдена'}), 404
        
        # Сохраняем конфигурацию
        with open(CONFIG_JSON, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        return jsonify({'success': True, 'message': 'Дисциплина удалена'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/config', methods=['GET'])
def get_full_config():
    """API: получить полную конфигурацию для редактирования"""
    try:
        config = load_config()
        if config:
            return jsonify(config)
        return jsonify({'error': 'Не удалось загрузить конфигурацию'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/config', methods=['PUT'])
def save_full_config():
    """API: сохранить полную конфигурацию"""
    try:
        config_data = request.json
        if not config_data:
            return jsonify({'error': 'Данные не переданы'}), 400
        
        # Сохраняем конфигурацию
        with open(CONFIG_JSON, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, ensure_ascii=False, indent=2)
        
        return jsonify({'success': True, 'message': 'Конфигурация сохранена'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== END ADMIN API ====================

@app.route('/')
def index():
    """Главная страница - интерактивный прогресс"""
    return send_file(os.path.join(EDUCATION_DIR, 'progress_interactive.html'))

@app.route('/admin')
def admin_panel():
    """Административная панель"""
    return send_file(os.path.join(EDUCATION_DIR, 'admin.html'))

@app.route('/reports')
def reports_page():
    """Страница просмотра отчетов"""
    return send_file(os.path.join(EDUCATION_DIR, 'reports.html'))

## Отдачу статики предоставляет Flask через static_folder/static_url_path (KISS)


@app.route('/lesson/<discipline>/<filename>')
def render_lesson_with_discipline(discipline, filename):
    """Рендерит markdown файлы как HTML с указанием дисциплины"""
    filepath = os.path.join(EDUCATION_DIR, discipline, filename)
    return render_lesson_content(filepath, filename, discipline)

@app.route('/lesson/<filename>')
def render_lesson(filename):
    """Рендерит markdown файлы как HTML (обратная совместимость)"""
    # Пробуем найти файл в разных папках дисциплин
    disciplines = get_all_disciplines()
    
    for disc in disciplines:
        filepath = os.path.join(EDUCATION_DIR, disc['directory'], filename)
        if os.path.exists(filepath):
            return render_lesson_content(filepath, filename, disc['id'])
    
    # Если не найден в папках дисциплин, ищем в корне (для обратной совместимости)
    filepath = os.path.join(EDUCATION_DIR, filename)
    if os.path.exists(filepath):
        return render_lesson_content(filepath, filename, None)
    
    return f'<h1>Файл {filename} не найден</h1>', 404

def render_lesson_content(filepath, filename, discipline_id=None):
    """Вспомогательная функция для рендеринга урока"""
    # Проверяем существование файла
    if not os.path.exists(filepath):
        return f'<h1>Файл {filename} не найден</h1>', 404
    
    # Читаем markdown
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            md_content = f.read()
    except Exception as e:
        return f'<h1>Ошибка чтения файла: {e}</h1>', 500
    
    # Конвертируем markdown в HTML
    html_content = markdown.markdown(
        md_content,
        extensions=['extra', 'codehilite', 'tables', 'fenced_code']
    )
    
    # Получаем тему из конфигурации или используем light по умолчанию
    config = load_config()
    default_theme = config.get('ui', {}).get('theme', 'light') if config else 'light'
    
    # Обертка с красивым стилем
    full_html = f"""
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{filename}</title>
        <link rel="stylesheet" href="/static/themes.css">
    </head>
    <body data-theme="{default_theme}">
        <div class="theme-switcher">
            <select onchange="changeTheme(this.value)">
                <option value="light">🌞 Светлая</option>
                <option value="dark">🌙 Темная</option>
                <option value="github">🐙 GitHub</option>
                <option value="monokai">🎨 Monokai</option>
            </select>
        </div>
        <div class="container">
            <a href="/" class="back-link">← Назад к прогрессу</a>
            {html_content}
        </div>
        <script>
            function changeTheme(theme) {{
                document.body.setAttribute('data-theme', theme);
                localStorage.setItem('selectedTheme', theme);
            }}
            // Восстанавливаем тему из localStorage
            const savedTheme = localStorage.getItem('selectedTheme') || '{default_theme}';
            document.body.setAttribute('data-theme', savedTheme);
            document.querySelector('.theme-switcher select').value = savedTheme;
        </script>
    </body>
    </html>
    """
    
    return full_html

if __name__ == '__main__':
    print("Запуск Flask сервера для управления прогрессом изучения")
    print(f"Рабочая директория: {EDUCATION_DIR}")
    print("Откройте: http://localhost:5000")
    print("Уроки: http://localhost:5000/lesson/<дисциплина>/<filename>.md")
    print("API Дисциплины: http://localhost:5000/api/disciplines")
    print("API Прогресс: http://localhost:5000/api/discipline/<дисциплина>/progress")
    print("API Отчет: http://localhost:5000/api/discipline/<дисциплина>/report")
    print("\nДля остановки нажмите Ctrl+C\n")
    
    app.run(debug=True, port=5000)
