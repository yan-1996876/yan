// 直接从工作区给 QQ 发语音条（不动正在跑的插件连接）
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const SDK = 'C:/Users/Administrator/.dsh/profiles/desktop/node_modules/@tencent-connect/qqbot-nodejs/dist/index.js'
const PATCH = 'C:/Users/Administrator/.dsh/profiles/desktop/cordis.patch.yml'
const OPENID = 'DF7E0976EB07C9C9B714C885446A1A10'

const yml = readFileSync(PATCH, 'utf8')
const appId = (yml.match(/appId:\s*"?(\d+)"?/) || [])[1]
const appSecret = (yml.match(/appSecret:\s*"?([A-Za-z0-9_\-]+)"?/) || [])[1]
if (!appId || !appSecret) throw new Error('读不到 appId/appSecret')

const mod = await import(pathToFileURL(SDK).href)
const QQBot = mod.QQBot ?? mod.default?.QQBot ?? mod.default
const bot = new QQBot({ appId, appSecret })

const file = process.argv[2]
const target = { scope: 'c2c', targetId: process.argv[3] || OPENID }
try {
  const res = await bot.sendVoice(target, { localPath: file })
  console.log('OK', JSON.stringify({ file_uuid: res?.upload?.file_uuid, msg: res?.message?.id }))
} catch (e) {
  console.log('FAIL', String(e && e.message ? e.message : e))
  if (e && e.cause) console.log('CAUSE', String(e.cause))
}
