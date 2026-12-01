import { Project, Node, SyntaxKind } from 'ts-morph';
import * as fs from 'node:fs';
import * as path from 'node:path';
import { arbitraryForParameter, type Parameter } from './generate_inputs';

interface Candidate {
 repository: string; filePath: string; relativePath: string; functionName: string;
 functionKind: string; line: number; parameters: Parameter[]; returnType: string;
 async: boolean; exported: boolean;
}
interface FileEntry { repository: string; filePath: string; functionCount: number }
const root = process.cwd();
const results = path.join(root, 'results');
const candidates: Candidate[] = JSON.parse(fs.readFileSync(path.join(results, 'function_inventory.json'), 'utf8'));
const files: FileEntry[] = JSON.parse(fs.readFileSync(path.join(results, 'typescript_file_inventory.json'), 'utf8'));
const project = new Project({skipAddingFilesFromTsConfig:true, compilerOptions:{noResolve:true,skipLibCheck:true}});
const grouped = new Map<string, Candidate[]>();
for (const c of candidates) { const list = grouped.get(c.filePath) ?? []; list.push(c); grouped.set(c.filePath,list); }
const selected = [];
const coverage = [];
for (const file of files) {
 const source = project.addSourceFileAtPath(file.filePath);
 const nodes = source.getDescendants().filter(n => Node.isFunctionDeclaration(n) || Node.isFunctionExpression(n) || Node.isArrowFunction(n) || Node.isMethodDeclaration(n));
 const ranked = (grouped.get(file.filePath) ?? []).map(c => {
  const matching = nodes.filter(n => n.getStartLineNumber() === c.line && n.getKindName() === c.functionKind);
  const n = matching.length === 1 ? matching[0] : undefined;
  const cls = n && Node.isMethodDeclaration(n) && Node.isClassDeclaration(n.getParent()) ? n.getParent() : undefined;
  const className = cls && Node.isClassDeclaration(cls) ? cls.getName() ?? '' : '';
  const classExported = !!(cls && Node.isClassDeclaration(cls) && cls.isExported() && !cls.isDefaultExport() && Node.isSourceFile(cls.getParent()));
  const isStatic = !!(n && Node.isMethodDeclaration(n) && n.isStatic());
  const usesThis = !!n?.getDescendants().some(x => [SyntaxKind.ThisKeyword,SyntaxKind.SuperKeyword,SyntaxKind.PrivateIdentifier].includes(x.getKind()));
  const parent = n?.getParent();
  const statement = parent && Node.isVariableDeclaration(parent) ? parent.getVariableStatement() : undefined;
  const topLevel = !!(n && (Node.isSourceFile(n.getParent()) || (statement && Node.isSourceFile(statement.getParent()))));
  const supportedParameters = c.parameters.every(p => !!arbitraryForParameter(p));
  let invocationStrategy = 'Unsupported', selectionReason = '', score = 0;
  if (!n) selectionReason = 'Ambiguous source location';
  else if (!supportedParameters) selectionReason = 'Unsupported parameter type';
  else if (c.functionName === '<anonymous>' || !/^[A-Za-z_$][\w$]*$/.test(c.functionName)) selectionReason = 'Unsupported function name';
  else if (['activate','deactivate','constructor'].includes(c.functionName)) selectionReason = 'Lifecycle or constructor requires context';
  else if (n.getText().includes('function*') || (Node.isMethodDeclaration(n) && !!n.getFirstChildByKind(SyntaxKind.AsteriskToken))) selectionReason = 'Generator requires specialized oracle';
  else if (topLevel && c.exported && !(Node.isFunctionDeclaration(n) && n.isDefaultExport())) { invocationStrategy='ExportedFunction'; score=100; }
  else if (classExported && className && isStatic) { invocationStrategy='StaticMethod'; score=80; }
  else if (classExported && className && !usesThis && !isStatic) { invocationStrategy='PrototypeMethod'; score=70; }
  else selectionReason = 'Requires instance state, closure, instrumentation or export resolution';
  if(score) selectionReason='Candidate for runtime verification';
  return {...c,className,isStatic,usesThis,topLevel,supportedParameters,invocationStrategy,selectionReason,score};
 }).sort((a,b)=>b.score-a.score || a.line-b.line);
 const best = ranked.find(c=>c.score>0);
 if(best) selected.push(best);
 coverage.push({repository:file.repository,filePath:file.filePath,functionCount:file.functionCount,selectionStatus:best?'Selected':file.functionCount?'Unsupported':'NoFunction',selectionReason:best?best.selectionReason:ranked.map(c=>c.selectionReason).filter((v,i,a)=>a.indexOf(v)===i).join('; ') || 'No function body discovered',candidates:ranked});
 project.removeSourceFile(source);
}
fs.writeFileSync(path.join(results,'selected_functions.json'),JSON.stringify(selected,null,2));
fs.writeFileSync(path.join(results,'function_selection_coverage.json'),JSON.stringify(coverage,null,2));
console.log(`Files: ${files.length}\nSelected: ${selected.length}\nNot selected: ${files.length-selected.length}`);
for(const c of selected) console.log(`${c.repository}/${c.relativePath}: ${c.className ? c.className+'.' : ''}${c.functionName} (${c.invocationStrategy})`);
