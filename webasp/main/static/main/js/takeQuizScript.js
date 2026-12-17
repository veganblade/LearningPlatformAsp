async function submitQuiz() {
    const answers = {};
    document.querySelectorAll('.question-block').forEach(block => {
        const id = block.dataset.questionId;
        const inputs = block.querySelectorAll('input:checked, textarea');
        answers[id] = Array.from(inputs).map(i => i.value);
    });
    const res = await fetch('/api/quiz/submit/{{ lesson.id }}/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken() },
        body: JSON.stringify({ answers })
    });
    const data = await res.json();
    document.getElementById('quizResult').style.display = 'block';
    document.getElementById('quizResult').innerHTML = `
        <h3>Результат: ${data.percent}% (${data.score}/${data.total})</h3>
        <p>${data.passed ? '✅ Тест пройден' : '❌ Тест не пройден'}</p>
    `;
    document.getElementById('quizForm').style.display = 'none';
}