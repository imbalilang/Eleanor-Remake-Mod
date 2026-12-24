// functions.exec adapter. Only use the project script after inspecting it.
(async (folder, spec, token, api = tools) => {
    if (!/^[a-f0-9]{64}$/.test(token)) throw Error("Invalid preview token");
    const quote = value => "'" + value.replaceAll("'", "''") + "'";
    const result = await api.exec_command({
        cmd: "python tools/cg_gate.py " + quote(folder) + " dispatch " + quote(spec) + " " + token,
        yield_time_ms: 30000, max_output_tokens: 32000
    });
    if (result.exit_code !== 0) throw Error(result.output || "Dispatch unavailable");
    const {args, number} = JSON.parse(result.output);
    if (!args) throw Error("Expected built-in provider");
    const response = await api.image_gen__imagegen(args);
    return {number, response};
})
