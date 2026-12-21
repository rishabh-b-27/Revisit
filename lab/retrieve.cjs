const {retrieve} = require('../hosted/assets/archive.js')
const deals = require('../sample.json')
const input = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
console.log(JSON.stringify(retrieve(input.question, deals)))
