import { Project, Node, SyntaxKind } from "ts-morph";
import * as fs from "node:fs";
import * as path from "node:path";

const ROOT = process.cwd();
const DATASET = path.join(ROOT, "dataset");
const RESULTS = path.join(ROOT, "results");
const EXCLUDED = new Set(["node_modules", ".git", "dist", "build", "out", "coverage"]);

function findTypeScriptFiles(directory: string): string[] {
    const files: string[] = [];
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
        const fullPath = path.join(directory, entry.name);
        if (entry.isSymbolicLink()) continue;
        if (entry.isDirectory()) {
            if (!EXCLUDED.has(entry.name)) files.push(...findTypeScriptFiles(fullPath));
        } else if (entry.isFile() && /\.(ts|tsx|mts|cts)$/.test(entry.name) && !/\.d\.(ts|mts|cts)$/.test(entry.name)) {
            files.push(fullPath);
        }
    }
    return files.sort();
}

function discoverRepository(repository: string) {
    if (path.basename(repository) !== repository || repository === "." || repository === "..") throw new Error("Invalid repository name");
    const repositoryPath = path.join(DATASET, repository);
    if (fs.lstatSync(repositoryPath).isSymbolicLink()) throw new Error("Repository is a symlink");
    const project = new Project({
        skipAddingFilesFromTsConfig: true,
        compilerOptions: { skipLibCheck: true, noResolve: true }
    });
    const files = findTypeScriptFiles(repositoryPath);
    const functions: Record<string, unknown>[] = [];
    const fileInventory: Record<string, unknown>[] = [];
    for (const file of files) {
        const before = functions.length;
        const source = project.addSourceFileAtPath(file);
        for (const node of source.getDescendants()) {
            if (!Node.isFunctionDeclaration(node) && !Node.isFunctionExpression(node) && !Node.isArrowFunction(node) && !Node.isMethodDeclaration(node)) continue;
            if (!node.getBody()) continue;
            const parent = node.getParent();
            let name = "<anonymous>";
            if (Node.isFunctionDeclaration(node) || Node.isFunctionExpression(node) || Node.isMethodDeclaration(node)) {
                name = node.getName() ?? name;
            }
            if (Node.isVariableDeclaration(parent)) name = parent.getName();
            const parameters = node.getParameters().map(p => ({
                name: p.getName(),
                type: p.getType().getText(p),
                optional: p.isOptional(),
                rest: p.isRestParameter()
            }));
            const exported = Node.isFunctionDeclaration(node)
                ? node.isExported()
                : Node.isVariableDeclaration(parent)
                    ? (parent.getVariableStatement()?.isExported() ?? false)
                    : false;
            functions.push({
                repository,
                filePath: file,
                relativePath: path.relative(repositoryPath, file),
                functionName: name,
                functionKind: node.getKindName(),
                line: node.getStartLineNumber(),
                parameters,
                returnType: node.getReturnType().getText(node),
                async: node.hasModifier(SyntaxKind.AsyncKeyword),
                exported
            });
        }
        fileInventory.push({ repository, filePath: file, functionCount: functions.length - before });
    }
    console.log(`Repository: ${repository}`);
    console.log(`TypeScript files: ${files.length}`);
    console.log(`Functions discovered: ${functions.length}`);
    return { functions, fileInventory };
}

const repositories = process.argv.slice(2);
if (repositories.length === 0) {
    console.error("Usage: npx tsx task3/discover_functions.ts <repository> ...");
    process.exit(1);
}
const allFunctions: Record<string, unknown>[] = [];
const allFiles: Record<string, unknown>[] = [];
for (const repository of repositories) {
    const result = discoverRepository(repository);
    allFunctions.push(...result.functions);
    allFiles.push(...result.fileInventory);
}
fs.mkdirSync(RESULTS, { recursive: true });
fs.writeFileSync(path.join(RESULTS, "function_inventory.json"), JSON.stringify(allFunctions, null, 2));
fs.writeFileSync(path.join(RESULTS, "typescript_file_inventory.json"), JSON.stringify(allFiles, null, 2));
console.log("\nFunction discovery complete.");
console.log(`Total files: ${allFiles.length}`);
console.log(`Total functions: ${allFunctions.length}`);
console.log("Results saved in results/");
