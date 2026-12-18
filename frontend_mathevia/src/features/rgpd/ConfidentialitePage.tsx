import { Link } from 'react-router-dom'
import { Card } from '@/shared/ui/Card'

/** Règles de confidentialité publiques (lien exigé par l'écran de consentement Google). */
export function ConfidentialitePage() {
  return (
    <div className="mx-auto max-w-[760px]">
      <h1 className="mb-4 text-3xl font-extrabold">Règles de confidentialité</h1>
      <div className="grid gap-4">
        <Card title="Données collectées">
          <ul className="list-disc pl-5 text-muted">
            <li>Votre compte : adresse e-mail, nom, prénom, rôle et mot de passe (conservé chiffré, jamais en clair).</li>
            <li>Votre profil et vos consentements, dont l'accord parental pour les mineurs.</li>
            <li>Votre activité pédagogique : ressources consultées, quiz, résultats, progression et copies rendues à votre enseignant, y compris les photos de vos feuilles (leur position GPS est retirée).</li>
            <li>Si vous choisissez de participer aux Battles : un pseudonyme tiré au hasard, vos réponses justes ou fausses, vos temps et vos points. Les autres joueurs ne voient jamais votre nom ; l'enseignant de votre classe le voit.</li>
            <li>Si vous êtes enseignant : vos classes, les contenus que vous écrivez et les adresses e-mail des élèves que vous invitez.</li>
            <li>Si vous rejoignez l'équipe d'un établissement : il voit vos classes et leurs résultats moyens, jamais ceux d'un élève.</li>
            <li>Les informations d'abonnement et de facturation, si vous souscrivez une offre.</li>
          </ul>
        </Card>
        <Card title="Utilisation">
          <p className="text-muted">
            Ces données servent uniquement à faire fonctionner Mathévia : vous identifier, assurer
            votre suivi pédagogique et, le cas échéant, gérer votre abonnement. Elles ne sont jamais
            revendues ni utilisées à des fins publicitaires.
          </p>
        </Card>
        <Card title="E-mails envoyés">
          <p className="text-muted">
            Mathévia envoie des e-mails de service (code de vérification à l'inscription,
            réinitialisation du mot de passe, consentement parental, invitation dans une classe ou un établissement, notifications de suivi) depuis un compte Gmail, via l'API Gmail. Cette
            autorisation sert seulement à envoyer ces messages : Mathévia ne lit pas de boîte de
            réception et n'accède à aucune autre donnée Google.
          </p>
        </Card>
        <Card title="Conservation">
          <p className="text-muted">
            Les codes de vérification expirent après 15 minutes et sont supprimés automatiquement.
            Une invitation dans une classe ou un établissement, avec l'adresse invitée, est effacée au plus tard après 30 jours.
            Une photo de copie jamais rendue est effacée après 30 jours. Une Battle est effacée au bout d'un an, ou dès que vous cessez d'y participer pour vos résultats. Les sessions expirées sont effacées après 30 jours. Les données du compte sont conservées
            tant que le compte existe.
          </p>
        </Card>
        <Card title="Vos droits">
          <p className="text-muted">
            Vous pouvez consulter, exporter ou faire supprimer vos données, et retirer votre
            consentement, depuis la page « Mes droits » de votre espace, après{' '}
            <Link to="/connexion">connexion</Link>.
          </p>
        </Card>
      </div>
    </div>
  )
}
