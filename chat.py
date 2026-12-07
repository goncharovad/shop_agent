"""Чат с агентом в терминале для проверки агента и инстументов"""
from agent.database import fresh_db
from agent.loop import run_agent

#одна база на весь разговор
conn = fresh_db()
#память разговора чтоб агент помнил, что было сказано ранее
history = []

print("Агент поддержки магазина курсов, чтобы выйти из чата нужна пустая строка или Ctrl+C")
while True:
    try:
        task = input("\nВы: ").strip()
    except (KeyboardInterrupt, EOFError):
        break
    if not task:
        break
    result = run_agent(conn, task, history=history, trace_name="chat", verbose=False)
    history = result["history"]
    for event in result["trace"]:
        if event["kind"] == "tool":
            #нужно для того чтобы видеть какие инструменты использует агент, в принципе нужен только для отладки ошбок
            print(f"   -> {event['tool']}({event['args']})")
    print(f"Агент: {result['answer']}")
    print(f"[{result['steps']} шаг., {result['tokens_in']} + {result['tokens_out']} токенов, {result['seconds']} с]")

print("\nДо свидания!")