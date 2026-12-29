// Runs ghost-cursor, which is a JavaScript library, on the tasks of a dataset:
//   npm install --prefix work/rivals/npm ghost-cursor@1.4.4 puppeteer-core
//   node ghost_cursor.mjs adserp
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const here = new URL('.', import.meta.url)
const { path } = createRequire(new URL('work/rivals/npm/', here))('ghost-cursor')
const folder = new URL(`work/${process.argv[2]}/`, here)
const tasks = JSON.parse(readFileSync(new URL('tasks.json', folder)))
const point = ([x, y]) => ({ x, y })
const paths = tasks.map(({ start, end }) => {
  const steps = path(point(start), point(end), { useTimestamps: true })
  return steps.map(({ timestamp, x, y }) => [
    (timestamp - steps[0].timestamp) / 1000, Math.round(x), Math.round(y)
  ])
})
writeFileSync(new URL('ghost-cursor.json', folder), JSON.stringify(paths))
