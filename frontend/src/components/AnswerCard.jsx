export default function AnswerCard({ result }) {
  const { answer, citations, grounded, unverifiedCitationCount } = result;

  return (
    <div className="answer-card">
      {!grounded && (
        <p className="warning">
          Some claims in this answer could not be verified against the retrieved sources. Treat with
          extra caution.
        </p>
      )}
      <p className="answer-text">{answer}</p>
      {citations.length > 0 && (
        <div className="citations">
          <span className="citations-label">Verified citations:</span>
          {citations.map((id) => (
            <span key={id} className="citation-badge" title={id}>
              {id.slice(0, 8)}
            </span>
          ))}
        </div>
      )}
      {unverifiedCitationCount > 0 && (
        <p className="hint">{unverifiedCitationCount} citation(s) could not be verified and were dropped.</p>
      )}
    </div>
  );
}
