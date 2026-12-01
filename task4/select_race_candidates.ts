import { Project, Node, SyntaxKind } from 'ts-morph';
import * as fs from 'node:fs';
import * as path from 'node:path';
const dir=path.resolve('results/task4');
const candidates=JSON.parse(fs.readFileSync(path.join(dir,'prioritized_candidates.json'),'utf8'));
const project=new Project({skipAddingFilesFromTsConfig:true,compilerOptions:{noResolve:true,skipLibCheck:true}});
const groups=new Map<string,any[]>();
for(const c of candidates){const key=path.resolve('dataset',c.repository,c.relativePath);const list=groups.get(key)||[];list.push(c);groups.set(key,list);}
const results:any[]=[];
for(const [file,items] of groups){
 let source;
 try {source=project.addSourceFileAtPath(file);} catch(e){for(const c of items)results.push({...c,status:'SourceUnavailable',reason:String(e)});continue;}
 const nodes=source.getDescendants().filter(n=>Node.isFunctionDeclaration(n)||Node.isMethodDeclaration(n)||Node.isArrowFunction(n)||Node.isFunctionExpression(n));
 for(const c of items){
 const matches=nodes.filter(n=>{const p=n.getParent();const name=('getName' in n?n.getName():undefined)||(Node.isVariableDeclaration(p)?p.getName():'<anonymous>');return name===c.functionName&&n.getStartLineNumber()===c.line;});
 if(matches.length!==1){results.push({...c,status:'Unresolved',reason:`Exact AST matches: ${matches.length}`});continue;}
 const n=matches[0];const p=n.getParent();const cls=Node.isMethodDeclaration(n)&&Node.isClassDeclaration(p)?p:undefined;
 const statement=Node.isVariableDeclaration(p)?p.getParent().getParent():undefined;
 const variableStatement=statement&&Node.isVariableStatement(statement)?statement:undefined;
 const top=Node.isFunctionDeclaration(n)?Node.isSourceFile(p):!!variableStatement&&Node.isSourceFile(variableStatement.getParent());
 const exported=Node.isFunctionDeclaration(n)?n.isExported():variableStatement?variableStatement.isExported():false;
 const simple=c.parameters.length<=2&&c.parameters.every((x:any)=>['string','number','boolean'].includes(x.type));
 const staticMethod=Node.isMethodDeclaration(n)&&n.isStatic();
 const body=n.getBody();const awaits=body?body.getDescendantsOfKind(SyntaxKind.AwaitExpression).map(a=>({line:a.getStartLineNumber(),expression:a.getExpression().getText()})):[];
 const status=!simple?'ComplexParameters':cls&&cls.isExported()&&staticMethod?'StaticReview':cls&&cls.isExported()?'InstanceReview':top&&exported?'ExportedReview':'AccessReview';
 results.push({...c,status,functionKind:n.getKindName(),className:cls?.getName()||null,classExported:cls?.isExported()||false,staticMethod,topLevel:top,exported,constructors:cls?.getConstructors().map(k=>k.getParameters().map(p=>({name:p.getName(),type:p.getType().getText(p)})))||[],awaitSites:awaits,reason:'Requires reviewed dependency controls and behavioral invariant before execution'});
 }
 project.removeSourceFile(source);
}
fs.writeFileSync(path.join(dir,'runtime_candidates.json'),JSON.stringify(results,null,2));
const counts:Record<string,number>={};for(const r of results)counts[r.status]=(counts[r.status]||0)+1;
console.log(JSON.stringify(counts,null,2));
for(const r of results.filter(r=>['ExportedReview','StaticReview','InstanceReview'].includes(r.status)).slice(0,30))console.log(r.status,r.repository,r.relativePath,r.className||'',r.functionName,r.line);
