/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.security.authorization;

import jakarta.servlet.http.HttpServletRequest;
import java.util.function.Supplier;
import org.apache.fineract.useradministration.domain.AppUser;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.access.intercept.RequestAuthorizationContext;
import org.springframework.security.web.util.UrlUtils;

/**
 * Denies self service users access to non self service APIs and vice versa.
 */
public class SelfServiceUserAuthorizationManager implements AuthorizationManager<RequestAuthorizationContext> {

    // check() is deprecated but still the abstract method of AuthorizationManager in Spring Security 6.5
    @SuppressWarnings("deprecation")
    @Override
    public AuthorizationDecision check(final Supplier<Authentication> authentication, final RequestAuthorizationContext context) {
        return authorize(authentication, context);
    }

    @Override
    public AuthorizationDecision authorize(final Supplier<Authentication> authentication, final RequestAuthorizationContext context) {
        final HttpServletRequest request = context.getRequest();
        if (!"OPTIONS".equalsIgnoreCase(request.getMethod())) {
            // the cast is intentional: as before, a principal that is not an AppUser is rejected with an error
            AppUser user = (AppUser) authentication.get().getPrincipal();

            String pathURL = UrlUtils.buildRequestUrl(request);
            boolean isSelfServiceRequest = pathURL != null && pathURL.contains("/self/");

            boolean notAllowed = (isSelfServiceRequest && !user.isSelfServiceUser()) || (!isSelfServiceRequest && user.isSelfServiceUser());

            if (notAllowed) {
                return new AuthorizationDecision(false);
            }
        }
        return new AuthorizationDecision(true);
    }
}
