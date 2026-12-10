from _cg1_build_io import read_file as _cg1_read_file, read_json as _cg1_read_json
import json
d=_cg1_read_json(__import__('os').environ.get('DOCS_IDX','/home/claude/build/docs_index.json'))
# 22.10.2026: «Участок :845» (8 листов) and «Вся территория» (2) are one filter «Территория»
for x in d['items']:
    if x['group'] in ('Участок :845','Вся территория'): x['group']='Территория'
order=['Склад готовой продукции','Территория','Швейный цех']
d['items'].sort(key=lambda x:(order.index(x['group']) if x['group'] in order else 9))
tpl=_cg1_read_file(__import__('os').environ.get('DOCS_TPL','/home/claude/build/docs_template.html'),encoding='utf-8')
with open(__import__('os').environ.get('DOCS_OUT','/home/claude/build/docs_v2.html'),'w',encoding='utf-8') as _cg1_output_file:
    _cg1_output_file.write(tpl.replace('/*__DATA__*/','const DOCS='+json.dumps(d,ensure_ascii=False).replace('<','\\u003c')+';'))   # 01.11.2026, замечание 10: «</script>» в данных не закроет скрипт
print(len(d['items']),'docs')
