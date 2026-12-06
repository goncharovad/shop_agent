"""Луп агента как у лектора в семинарском ноутбуке loop.ipynb"""
import json
import time

from agent.llm import chat
from agent.prompts import SYSTEM_PROMPT
from agent.tools import TOOLS, execute
from agent.tracing import save_trace

MAX_STEPS = 8
LIMIT_ANSWER = "Пожалуйста напишите обращение на support@example.com, вам поможет решить проблему наш специалист"

#цикл диалога, вопросы покупателя и ответы агента, с вызовами инструментов и сохранением трейса
def run_agent(conn, task, history=None, max_steps=MAX_STEPS, trace_name="run", verbose=True):
    """Цикл диалога, вопросы покупателя и ответы агента, с вызовами инструментов и сохранением трейса"""
    started = time.time()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + (history or []) + [{"role": "user", "content": task}]
    trace = [{"step": 0, "kind": "user", "content": task}]
    tokens_in=tokens_out = 0

    for step in range(1, max_steps + 1):
        response = chat(messages, tools=TOOLS)
        usage = response["usage"]
        tokens_in += usage["prompt_tokens"]
        tokens_out += usage["completion_tokens"]
        message = response["choices"][0]["message"]
        messages.append(message)
        calls = message.get("tool_calls") or []
        trace.append({"step": step, "kind": "model", "content": message.get("content"),
                      "tool_calls": [call["function"]["name"] for call in calls],
                      "tokens_in": usage["prompt_tokens"], "tokens_out": usage["completion_tokens"]})
        #если модель не вызвала инструментов, значит она дала ответ на вопрос пользователя
        if not calls:
            if verbose:
                print(f"{step}  ответ: {message['content']}")
            return finish(message["content"], messages, trace, step, tokens_in, tokens_out, started, trace_name, False)
        #если модель вызвала инструменты, то выполняем их и добавляем результаты в историю
        for call in calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"]["arguments"])
                result = execute(conn, name, args)
            except json.JSONDecodeError:
                args, result = call["function"]["arguments"], {"error": "Аргументы — не JSON"}
            trace.append({"step": step, "kind": "tool", "tool": name, "args": args, "result": result})
            if verbose:
                print(f"{step}  {name}({args}) → {result}")
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result, ensure_ascii=False)})
    #если модель не дала ответа на вопрос пользователя за max_steps шагов, то возвращаем LIMIT_ANSWER
    if verbose:
        print("остановлен: max_steps")
    return finish(LIMIT_ANSWER, messages, trace, max_steps, tokens_in, tokens_out, started, trace_name, True)

#завершение прогона, сбор статистики и сохранение трейса
def finish(answer, messages, trace, steps, tokens_in, tokens_out, started, trace_name, stopped):
    """Собираем результат прогона и сохраняем трейс"""
    seconds = round(time.time() - started, 2)
    trace.append({"kind": "final", "answer": answer, "steps": steps, "tokens_in": tokens_in,
                  "tokens_out": tokens_out, "seconds": seconds, "stopped_by_limit": stopped})
    return {
        "answer": answer,
        "history": messages[1:],
        "trace": trace,
        "steps": steps,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "seconds": seconds,
        "stopped_by_limit": stopped,
        "trace_path": str(save_trace(trace_name, trace)),
    }