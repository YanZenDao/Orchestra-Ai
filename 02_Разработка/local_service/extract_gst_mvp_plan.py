"""Read-only, exact plan projection. Never saves/edits its workbook."""
from pathlib import Path
import json,hashlib,warnings,datetime
warnings.filterwarnings('ignore')
import openpyxl
def extract(root):
 root=Path(root);path=root/'00_Управление/ГСТ. План мероприятий.xlsm';raw=path.read_bytes();w=openpyxl.load_workbook(path,data_only=False,read_only=False);years=[]
 def value(v):return v.isoformat()if isinstance(v,(datetime.datetime,datetime.date))else v
 months=['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь']
 for sheet in w:
  if not sheet.title.isdigit():continue
  tasks=[];month='';rows=[];section='Основной план'
  for row in range(1,sheet.max_row+1):
   cells=[sheet.cell(row,c)for c in range(1,sheet.max_column+1)];v=[value(c.value)for c in cells];rows.append({'row':row,'values':v,'links':{c.coordinate:c.hyperlink.target for c in cells if c.hyperlink}})
   if isinstance(v[0],str)and v[0].strip().casefold()in[m.casefold()for m in months]:month=v[0].strip()
   elif isinstance(v[0],str)and v[0].startswith('Резерв следующего этапа'):section=v[0];month='Резерв'
   if isinstance(v[0],(int,float))and v[1]is not None:
    tasks.append({'id':'plan-'+sheet.title+'-'+str(row),'row':row,'year':sheet.title,'month':month,'section':section,'sequence':v[0],'title':v[1],'status':v[2],'source':v[3],'taskUrl':cells[4].hyperlink.target if cells[4].hyperlink else v[4],'description':v[5],'values':v})
  years.append({'year':sheet.title,'tasks':tasks,'rawRows':rows,'columns':[value(sheet.cell(2,c).value)for c in range(1,sheet.max_column+1)]})
 assert path.read_bytes()==raw,'Plan changed unexpectedly'
 return {'sourceSha256':hashlib.sha256(raw).hexdigest(),'years':years,'months':months,'sourceSheetContentPreserved':True}
