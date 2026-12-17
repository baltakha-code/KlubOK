import assert from 'node:assert/strict';
import {fixture, update} from '../cloud/test/fixture.mjs';

const f = fixture();
const visitor = 123, admin = Number(f.env.ADMIN_CHAT_ID);
let sequence = 0;
async function show(chat, text, expected) {
  const offset = f.sent.length;
  const response = await f.request('/telegram', update(++sequence, text, chat));
  assert.equal(response.status, 200);
  const messages = f.sent.slice(offset);
  assert.equal(messages[0]?.chat_id, chat);
  console.log('\n' + (chat === admin ? 'Администратор' : 'Посетитель') + ' → ' + text);
  for (const message of messages) {
    console.log(message.chat_id === chat ? 'Бот →' : 'Уведомление администратору →', message.text);
  }
  assert.match(messages[0].text, expected);
  return messages[0].text;
}

console.log('КлубОК • автономная репетиция\nTelegram и ответы модели имитируются. Очередь и журнал работают в памяти.');
try {
  await show(visitor, 'Можно прийти с друзьями?', /отдельная заявка/);
  await show(visitor, '/report', /только администратору/);
  console.log('\n[Имитируем выбор темы equipment моделью]');
  f.env.AI.run = async () => ({response: {topic: 'equipment'}});
  await show(visitor, 'У кого попросить сцену и микрофоны для своего концерта?', /оборудован/);
  await show(visitor, '/human', /учебного бота/);
  const id = f.actor.pending()[0].case_id;
  await show(admin, '/queue', new RegExp(id));
  await show(admin, '/resolve ' + id, /закрыто/);
  await show(admin, '/queue', /пуста/);
  console.log('\n[Имитируем недоступность модели]');
  f.env.AI.run = async () => { throw new Error('Offline'); };
  await show(visitor, 'Куда сходить вечером?', /недоступна/);
  const report = await show(admin, '/report', /Ответов через нейросеть: 1/);
  assert.match(report, /Сбоев модели: 1/);
  assert.match(report, /Открытых обращений: 1/);
  await show(admin, '/verify', /Цепочка корректна/);
  console.log('\nВсе шаги пройдены. Тестовые данные не отправлялись в Telegram или Cloudflare.');
} finally {
  f.db.close();
}
