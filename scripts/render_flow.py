from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parents[1]
labels=[
'Сообщение в личном Telegram-чате',
'Команда: справка или отчёт\nПрава администратора проверяются по ID',
'Вопрос: длина и запреты\nПустой / длинный ввод → подсказка; атака → отказ',
'Классификация: вопрос, заявка, жалоба,\nнеизвестный запрос, отказ, некорректный ввод',
'Поиск ответа в базе по вопросу и ключевым словам\nНеобязательная локальная модель выбирает тему',
'Ответ из базы либо обезличенная очередь\nПри сбое модели — правила и запасное сообщение',
'Метаданные и SHA-256 цепочка\nprev_hash → hash; проверка checkpoint',
'Отправка ответа в Telegram\nТекст и Telegram ID не сохраняются в журнале',
'Отчёт / CSV / PM4Py анализ\nУчебные тесты отдельно от Telegram-журнала']
fig,ax=plt.subplots(figsize=(9,12),layout='constrained')
ax.set_xlim(0,1); ax.set_ylim(0,1); ax.axis('off')
ax.set_title('Схема работы учебного бота «КлубОК»',fontsize=17,pad=20)
for i,label in enumerate(labels):
    y=.94-i*.105
    ax.text(.5,y,label,ha='center',va='center',fontsize=11,
            bbox=dict(boxstyle='round,pad=0.7',facecolor='#eff6ff',edgecolor='#2563eb'))
    if i<len(labels)-1:
        ax.annotate('',xy=(.5,y-.075),xytext=(.5,y-.04),arrowprops=dict(arrowstyle='->',color='#334155',lw=1.5))
path=root/'docs/flow.png'
fig.savefig(path,dpi=150)
print(path)
