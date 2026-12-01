import { Project, Node, SyntaxKind } from 'ts-morph';
import * as fs from 'node:fs';
import * as path from 'node:path';
const root=process.cwd();
const excluded=new Set(['node_modules','.git','dist','build','out','coverage']);
function walk(dir:string):string[]{return fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>{const p=path.join(dir,e.name);return e.isSymbolicLink()?[]:e.isDirectory()?excluded.has(e.name)?[]:walk(p):/\.(ts|tsx|mts|cts)$/.test(e.name)&&!/\.d\.(ts|mts|cts)$/.test(e.name)?[p]:[];});}
const names=process.argv.slice(2);if(!names.length)throw Error('Supply repository names');
const output=[];const inventory=[];
for(const repository of names){const base=path.resolve(root,'dataset',repository);const project=new Project({skipAddingFilesFromTsConfig:true,compilerOptions:{noResolve:true,skipLibCheck:true}});let count=0;
for(const filePath of walk(base)){const source=project.addSourceFileAtPath(filePath);let candidates=0;
for(const n of source.getDescendants()){if(!(Node.isFunctionDeclaration(n)||Node.isMethodDeclaration(n)||Node.isArrowFunction(n)||Node.isFunctionExpression(n)))continue;const body=n.getBody();if(!body)continue;
const text=body.getText();const awaits=body.getDescendantsOfKind(SyntaxKind.AwaitExpression).length;const async=n.hasModifier(SyntaxKind.AsyncKeyword);const promise=/\bPromise\s*\.|\.then\s*\(|\.catch\s*\(/.test(text);if(!async&&!awaits&&!promise)continue;
const parent=n.getParent();const name=('getName' in n?n.getName():undefined)||(Node.isVariableDeclaration(parent)?parent.getName():'<anonymous>');const state=/\bthis\s*\.|\b(?:cache|state|shared|pending|queue|map)\b/i.test(text);const mutation=/\+\+|--|\.(?:set|delete|push|splice|clear)\s*\(|\bthis\.[\w.]+\s*(?:[+\-*/]?=)(?!=)/.test(text);const concurrent=/Promise\s*\.\s*(?:all|race|allSettled|any)\s*\(/.test(text);const score=(awaits?2:0)+(state?2:0)+(mutation?2:0)+(concurrent?1:0);
output.push({repository,filePath,relativePath:path.relative(base,filePath),functionName:name,line:n.getStartLineNumber(),async,awaits,promise,state,mutation,concurrent,score,parameters:n.getParameters().map(p=>({name:p.getName(),type:p.getType().getText(p)}))});candidates++;count++;}
inventory.push({repository,filePath,candidates});project.removeSourceFile(source);}
console.log(`${repository}: ${count} async candidates`);}
const dir=path.join(root,'results/task4');fs.mkdirSync(dir,{recursive:true});output.sort((a,b)=>b.score-a.score);fs.writeFileSync(path.join(dir,'async_candidates.json'),JSON.stringify(output,null,2));fs.writeFileSync(path.join(dir,'async_file_inventory.json'),JSON.stringify(inventory,null,2));console.log(`Files: ${inventory.length}; candidates: ${output.length}`);
