import {readFileSync,writeFileSync,mkdirSync,copyFileSync,readdirSync} from 'node:fs'
const assets = {}
for(const name of readdirSync('assets')){
 if(!/^[\w-]+\.(html|js|css|xlsx)$/.test(name)) throw Error(name)
 assets['/'+name] = readFileSync('assets/'+name,name.endsWith('.xlsx')?'base64':'utf8')
}
mkdirSync('dist/server',{recursive:true})
mkdirSync('dist/.openai',{recursive:true})
copyFileSync('.openai/hosting.json','dist/.openai/hosting.json')
writeFileSync('dist/server/index.js', 'const assets='+JSON.stringify(assets)+';\n'+readFileSync('worker/index.js','utf8'))
