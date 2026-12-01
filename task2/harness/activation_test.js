const vscode = require("vscode");
const fs = require("fs");
const path = require("path");

async function run() {
    const extensionPath = "/workspace";
    const manifestPath = path.join(
        extensionPath,
        "package.json"
    );

    try {
        const manifest = JSON.parse(
            fs.readFileSync(manifestPath, "utf8")
        );

        if (!manifest.publisher || !manifest.name) {
            throw new Error(
                "Extension publisher or name is missing"
            );
        }

        const extensionId =
            `${manifest.publisher}.${manifest.name}`;

        console.log(
            `[COMP6710] Extension ID: ${extensionId}`
        );

        const extension =
            vscode.extensions.getExtension(extensionId);

        if (!extension) {
            throw new Error(
                `Extension not found: ${extensionId}`
            );
        }

        console.log(
            "[COMP6710] Attempting extension activation"
        );

        await extension.activate();

        if (!extension.isActive) {
            throw new Error(
                "Extension did not become active"
            );
        }

        console.log(
            "[COMP6710] ACTIVATION_PASSED"
        );

        fs.writeFileSync(
            "/tmp/comp6710-activation-result.json",
            JSON.stringify({
                extensionId,
                status: "Passed",
                isActive: extension.isActive
            })
        );

    } catch (error) {
        const message =
            error instanceof Error
                ? error.message
                : String(error);

        console.error(
            `[COMP6710] ACTIVATION_FAILED: ${message}`
        );

        fs.writeFileSync(
            "/tmp/comp6710-activation-result.json",
            JSON.stringify({
                status: "Failed",
                error: message
            })
        );

        throw error;
    }
}

module.exports = { run };
