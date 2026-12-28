import fs from 'node:fs';
import path from 'node:path';

const target='dist/pages';
fs.rmSync(target,{recursive:true,force:true});
fs.cpSync('public',target,{
 recursive:true,
 filter:source=>!source.split(path.sep).join('/').includes('/data/cad-previews/')
});
const index=path.join(target,'index.html');
const html=fs.readFileSync(index,'utf8').replace('window.TAR_HOSTED=true;','window.TAR_HOSTED=true;window.TAR_STATIC_HOST=true;');
fs.writeFileSync(index,html);
fs.writeFileSync(path.join(target,'.nojekyll'),'');
const catalog=JSON.parse(fs.readFileSync(path.join(target,'data/catalog.json'),'utf8'));
if(catalog.documents.length!==360||!catalog.sourceRoot.startsWith('Carpeta OTI-SGR'))throw Error('Public catalog validation failed');
console.log(JSON.stringify({built:true,documents:catalog.documents.length,target}));
